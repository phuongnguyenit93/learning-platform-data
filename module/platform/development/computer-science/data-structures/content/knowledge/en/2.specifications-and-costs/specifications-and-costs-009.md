# Chi phí xây dựng ban đầu và chi phí cập nhật về sau

Trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, chúng ta không chỉ hỏi một thao tác tìm kiếm, chèn hay xóa mất bao lâu, mà còn phải hỏi: **mất bao nhiêu công để tạo cấu trúc từ dữ liệu ban đầu, và phải trả thêm bao nhiêu khi dữ liệu thay đổi trong suốt thời gian sử dụng?** Đây là một phần cốt lõi của chương **Đặc tả và chi phí**.

Một cấu trúc có thể được xây dựng rất nhanh nhưng cập nhật tốn kém; cấu trúc khác cần chuẩn bị chỉ mục hoặc phân bổ bộ nhớ nhiều hơn, đổi lại xử lý được các lần cập nhật tiếp theo hiệu quả hơn. Mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị đều có những đánh đổi riêng. Lựa chọn đúng phụ thuộc vào đặc tả thao tác, bất biến phải duy trì, độ phức tạp thời gian và bộ nhớ, cũng như khối lượng công việc thực tế.

## 1. Mô hình chi phí theo vòng đời

Giả sử có `n₀` phần tử đầu vào, sau khi dựng xong hệ thống thực hiện `u` lần cập nhật và `q` lần truy vấn. Ta tách các chi phí:

- **Chi phí xây dựng ban đầu (build cost):** đọc dữ liệu, cấp phát vùng lưu trữ, sắp xếp, liên kết các nút, tính hàm băm, xây cây, tạo heap hoặc lập danh sách kề.
- **Chi phí cập nhật (update cost):** chèn, xóa, đổi giá trị hoặc khóa, thay đổi cạnh trong đồ thị và các thao tác điều chỉnh cần thiết để giữ cấu trúc hợp lệ.
- **Chi phí truy vấn (query cost):** đọc theo chỉ số, tra khóa, tìm min/max, duyệt, kiểm tra cạnh, tìm phần tử theo thứ tự.
- **Chi phí tái xây dựng (rebuild cost):** tính lại một phần hoặc toàn bộ cấu trúc, chẳng hạn tạo lại chỉ mục hay sắp xếp lại dữ liệu sau một đợt cập nhật.
- **Chi phí bộ nhớ:** vùng chứa dữ liệu, phần tử dự phòng, con trỏ, bảng chỉ mục, vùng tạm khi dựng lại và các phiên bản cũ còn giữ.

Một mô hình khái quát cho **thời gian thực thi** là:

```text
T_total = T_build(n0)
        + Σ T_update(i, n_i)
        + Σ T_query(j, n_j)
        + Σ T_rebuild(k)
```

Ở đây `n_i` là kích thước cấu trúc tại thời điểm thao tác thứ `i`: chi phí cập nhật có thể tăng khi dữ liệu lớn lên. **Bộ nhớ không cộng trực tiếp vào thời gian**; hãy đánh giá riêng mức sử dụng thường xuyên, bộ nhớ đỉnh và chi phí cấp phát/giải phóng của từng phương án.

Nếu có `u` lần cập nhật cùng loại và `q` truy vấn cùng loại, có thể dùng biểu thức gần đúng để lập kế hoạch:

```text
T_total ≈ B(n0) + u × U(n) + q × Q(n) + R
```

Biểu thức này chỉ là ước lượng khi `n` ít thay đổi hoặc khi `U(n)`, `Q(n)` biểu diễn chi phí trung bình phù hợp với khối lượng thực tế. Khi cần phân tích chính xác, phải tính từng thời điểm và cả những lần cập nhật khiến cấu trúc đổi kích thước.

### 1.1. Không nhầm các loại độ phức tạp

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Trường hợp xấu nhất** | Cận thời gian lớn nhất cho một thao tác với kích thước đầu vào đã cho | Một lần `append` khi mảng động phải cấp phát lại có thể là O(n). |
| **Trung bình theo phân bố đầu vào** | Kỳ vọng trên một mô hình xác suất về dữ liệu hoặc trường hợp đầu vào | Tra cứu bảng băm thường được mô tả là O(1) kỳ vọng trong điều kiện băm/phân bố khóa thích hợp. |
| **Khấu hao (amortized)** | Tổng chi phí của một chuỗi thao tác được phân bổ trên số thao tác, không đòi hỏi đầu vào ngẫu nhiên | Dãy `append` vào mảng động tăng sức chứa theo hệ số có O(1) khấu hao mỗi lần. |
| **Chi phí xây dựng hàng loạt** | Xây một cấu trúc từ toàn bộ dữ liệu đã có ngay từ đầu | `heapify` xây binary heap từ `n` phần tử trong O(n). |

Một thao tác O(1) **khấu hao** vẫn có thể xuất hiện lần chậm O(n). Một thao tác O(1) **kỳ vọng** chưa có nghĩa là cận xấu nhất O(1). Cần ghi chính xác giả định khi so sánh.

## 2. Xây từ đầu khác với thêm từng phần tử

Cùng một trạng thái cuối có thể được tạo theo nhiều cách, với độ phức tạp khác nhau.

### 2.1. Mảng động: biết trước số phần tử có lợi gì?

Muốn chứa `n` phần tử trong mảng động, có thể thêm lần lượt từng phần tử. Nếu chiến lược tăng `capacity` theo hệ số lớn hơn 1, tổng thời gian cho `n` lần `append` từ mảng rỗng thường là **O(n)** khấu hao, dù một số lần phải sao chép bộ đệm.

Nếu biết `n` từ đầu, cách triển khai hỗ trợ **reserve/preallocate** có thể cấp phát đủ dung lượng trước, giảm số lần cấp phát lại. Tuy nhiên, việc dự trữ dung lượng không có nghĩa `n` phần tử đã được khởi tạo, và không phải ngôn ngữ/API nào cũng có `reserve`.

Ví dụ trong Python, `list` tự quản lý bộ đệm, còn biểu thức `[None] * n` tạo ngay `n` phần tử mang giá trị `None`; nó **thay đổi cả kích thước logic**, không tương đương lời gọi chỉ dự trữ sức chứa.

### 2.2. Binary heap: dựng hàng loạt O(n), thêm dần O(n log n)

Giả sử có `n` mức ưu tiên cần tổ chức thành một **min-heap**.

- **Thêm từng phần tử:** gọi `heappush` liên tiếp. Mỗi lần thêm tốn nhiều nhất O(log n) để đưa phần tử lên vị trí hợp lệ; tổng cận trên là **O(n log n)**.
- **Dựng hàng loạt:** dùng thuật toán `heapify` từ các nút cuối đi lên. Tổng chi phí là **O(n)**.

Độ phức tạp O(n) có vẻ bất ngờ vì thao tác điều chỉnh tại một nút có thể O(log n). Lý do là phần lớn nút nằm gần lá: chúng có chiều cao nhỏ và cần rất ít bước điều chỉnh. Chỉ một số ít nút gần gốc mới có thể cần nhiều bước.

```python
import heapq

priorities = [8, 3, 9, 1, 7, 4, 2]

heapq.heapify(priorities)   # O(n), biến đổi chính list đầu vào.
heapq.heappush(priorities, 5)  # O(log n).
smallest = heapq.heappop(priorities)  # O(log n).

print(smallest)  # 1
```

Trong một heap nhị phân, bất biến cần giữ là **khóa của nút cha không lớn hơn khóa của các nút con** đối với min-heap. Sau khi xây, mỗi thao tác chèn/lấy phần tử nhỏ nhất chỉ điều chỉnh một đường đi có chiều dài O(log n), thay vì dựng lại toàn bộ heap.

Lưu ý: `heapq` của Python không cung cấp trực tiếp thao tác “tìm và thay ưu tiên của phần tử theo ID”. Nếu chưa có vị trí của phần tử, việc tìm nó trong heap có thể mất O(n). Một *indexed priority queue* có bảng ánh xạ ID → vị trí có thể hỗ trợ cập nhật ưu tiên trong O(log n), nhưng phải trả thêm bộ nhớ và công duy trì chỉ mục.

### 2.3. Cây tìm kiếm và dữ liệu đã sắp xếp

Với cây tìm kiếm nhị phân:

- Chèn `n` khóa bằng các thao tác chèn vào **cây tự cân bằng** có cận O(n log n).
- Chèn vào cây **không cân bằng** với thứ tự đầu vào bất lợi, như dãy tăng dần, có thể tạo cây dạng dây xích và tốn O(n²) tổng cộng.
- Nếu **đã có dãy khóa sắp xếp** và thuật toán hỗ trợ dựng cây cân bằng bằng cách chọn phần tử giữa làm gốc, có thể xây cây trong O(n). Nếu dữ liệu chưa được sắp xếp và việc sắp xếp là cần thiết, phải tính thêm chi phí của bước đó.

Không được so sánh “xây cây O(n)” với “chèn từng khóa O(log n)” mà bỏ qua điều kiện đầu vào hoặc thuật toán dựng cây.

### 2.4. Bảng băm và đồ thị

Bảng băm thường xây bằng cách chèn các cặp khóa–giá trị. Với hàm băm và chiến lược quản lý tải phù hợp, **xây từ `n` mục có thời gian O(n) kỳ vọng/khấu hao**. Nhưng phải tính khả năng bảng cần mở rộng (*rehash*) và tình huống xung đột hàm băm. Một lần rehash phải chuyển lại khoảng O(n) mục.

Với đồ thị có `V` đỉnh và `E` cạnh:

- Dựng **danh sách kề** từ dữ liệu đầu vào thường O(V + E), nếu tạo được vị trí lưu từng đỉnh và thêm cạnh vào danh sách kề với chi phí O(1) khấu hao, không kiểm tra trùng cạnh từng lần.
- Khởi tạo **ma trận kề** cần O(V²) thời gian và bộ nhớ để cấp phát/khởi tạo các ô, dù đồ thị có rất ít cạnh.
- Sau khi xây, kiểm tra hoặc đổi trạng thái cạnh trong ma trận kề là O(1) khi biết chỉ số hai đỉnh; danh sách kề thông thường có thể phải quét O(deg(v)) để tìm cạnh của đỉnh `v`.

Một bước xây dựng đắt hơn có thể đáng giá nếu nó đổi lấy truy vấn hoặc cập nhật cần thiết nhanh hơn nhiều lần về sau.

## 3. Bảng so sánh xây dựng và cập nhật

Bảng sau dùng mô hình triển khai thường gặp. `n` là số phần tử; `V`, `E` là số đỉnh và cạnh; `deg(v)` là bậc của đỉnh `v`. Các thao tác “theo vị trí” giả định đã biết chỉ số hoặc con trỏ thích hợp, không tính thời gian tìm vị trí trừ khi được nêu.

| Cấu trúc | Chi phí xây dựng ban đầu | Cập nhật điển hình | Điểm cần chú ý |
|---|---|---|---|
| **Mảng cố định** | Khởi tạo `n` giá trị: O(n). | Gán một phần tử theo chỉ số: O(1). | Không tự mở rộng độ dài. Nếu cần sức chứa lớn hơn, thường phải tạo bộ đệm mới và chuyển dữ liệu O(n). |
| **Mảng động** | Thêm `n` phần tử từ rỗng: O(n) khấu hao. | Thêm cuối: O(1) khấu hao; chèn/xóa giữa: O(n). | Một lần mở rộng bộ đệm có thể O(n); phải xét `size` và `capacity`. |
| **Danh sách liên kết đơn** | O(n) nếu thêm cuối với con trỏ `tail`; O(n²) nếu mỗi lần phải duyệt từ đầu để tìm đuôi. | Thêm đầu: O(1); xóa sau nút đã biết: O(1); tìm nút: O(n). | Thay nút dễ khi đã có vị trí, nhưng chi phí tìm vị trí có thể chi phối. |
| **Stack** | Đẩy `n` phần tử: O(n) tổng cộng với cài đặt phù hợp. | `push`/`pop`: O(1) với linked stack; thường O(1) khấu hao với dynamic array. | LIFO; giới hạn dung lượng có thể làm thao tác đẩy thất bại khi đầy. |
| **Queue/deque** | Thêm `n` phần tử: O(n) tổng cộng với cài đặt phù hợp. | Thêm cuối/lấy đầu: O(1) với ring buffer đủ chỗ; thường O(1) khấu hao khi bộ đệm có thể lớn lên. | FIFO; xóa đầu của mảng thông thường bằng cách dịch dãy có thể là O(n). |
| **Bảng băm** | O(n) kỳ vọng/khấu hao khi băm phân bố phù hợp. | Thêm, xóa, thay giá trị theo khóa: O(1) kỳ vọng; có lần O(n). | Rehash và xung đột; phải duy trì khóa và hàm băm nhất quán. |
| **Cây tìm kiếm tự cân bằng** | Chèn lần lượt `n` khóa: O(n log n). | Chèn/xóa/tìm theo khóa: O(log n). | Đổi khóa thường được xử lý như xóa khóa cũ rồi chèn khóa mới; bảo toàn thứ tự và cân bằng. |
| **Binary heap** | `heapify`: O(n); thêm dần: O(n log n) cận trên. | `push`/`pop`: O(log n). | Tìm phần tử bất kỳ có thể O(n); cập nhật ưu tiên nhanh cần thêm cơ chế định vị. |
| **Đồ thị dạng danh sách kề** | O(V + E) trong các giả định nêu trên. | Thêm cạnh: O(1) khấu hao nếu chỉ nối vào danh sách; xóa cạnh: thường O(deg(v)) để tìm. | Kiểm tra cạnh trùng, đồ thị vô hướng và cấu trúc tập hợp kề có thể làm chi phí khác đi. |
| **Đồ thị dạng ma trận kề** | O(V²). | Thêm/xóa/kiểm tra cạnh theo chỉ số: O(1). | Thêm một đỉnh vào ma trận dùng vùng nhớ liên tục có thể cần tạo lại ma trận O(V²). |

Chi phí “xây dựng” và “cập nhật” không phải hai hằng số độc lập: cách xây dựng ban đầu quyết định cấu trúc còn giữ chỉ mục nào, có khoảng trống nào, có cân bằng hay không và phải bảo toàn bất biến gì trong mỗi lần sửa.

## 4. Cập nhật cục bộ, cập nhật dây chuyền và xây dựng lại

Hãy phân biệt ba kiểu thay đổi rất khác nhau.

### 4.1. Cập nhật cục bộ

Một thao tác chỉ thay một số vị trí giới hạn. Ví dụ:

- `a[i] = x` trên mảng khả biến: O(1) nếu chỉ số hợp lệ.
- Đổi giá trị gắn với một khóa có sẵn trong bảng băm: O(1) kỳ vọng, giả sử khóa không bị đổi và không đòi hỏi cập nhật các chỉ mục phụ.
- Chèn nút mới vào đầu danh sách liên kết: O(1).

Điều kiện ngầm là thao tác này **không phải sửa thêm một cấu trúc thứ cấp**. Nếu ngoài bảng băm còn có danh sách sắp theo điểm, một lần đổi điểm có thể nhanh trong bảng băm nhưng buộc cập nhật thêm vị trí sắp xếp.

### 4.2. Cập nhật có hiệu ứng dây chuyền

Một thay đổi nhỏ về mặt dữ liệu có thể khiến nhiều phần tử cấu trúc phải di chuyển:

- Chèn một số vào giữa mảng đã sắp xếp phải dịch phần đuôi: O(n).
- Thay gốc của heap bằng phần tử cuối rồi điều chỉnh xuống dưới: O(log n), dù chỉ xóa một phần tử.
- Cập nhật cây AVL hoặc cây đỏ–đen có thể cần xoay và cập nhật thông tin cân bằng dọc đường đi: O(log n).
- Xóa một đỉnh khỏi đồ thị phải xử lý những cạnh liên quan; tổng chi phí phụ thuộc biểu diễn đồ thị và bậc đỉnh.

**Chi phí phụ thuộc invariant:** mảng sắp xếp phải giữ thứ tự, heap phải giữ quan hệ cha–con, cây tìm kiếm phải giữ thứ tự và tính cân bằng, bảng băm phải giữ quy tắc tìm khóa.

### 4.3. Xây dựng lại toàn bộ

Thay vì cập nhật một cấu trúc phức tạp sau mỗi sự kiện, có thể lưu thay đổi và **dựng lại theo lô**.

Ví dụ hệ thống nhận các số điểm và duy trì danh sách sắp xếp. Nếu mỗi lần có điểm mới đều chèn đúng chỗ trong mảng đã sắp, tổng chi phí cho `k` lần chèn có thể lên đến **O(kn + k²)** do dịch chuyển, khi mảng tăng dần từ `n` phần tử.

Nếu có thể trì hoãn truy vấn yêu cầu thứ tự, gom `k` điểm mới rồi sắp xếp toàn bộ `n + k` phần tử có chi phí **O((n + k) log(n + k))**. Khi mảng cũ đã sắp xếp, còn có cách tốt hơn trong trường hợp thêm thuần túy: sắp xếp `k` điểm mới rồi **trộn hai dãy đã sắp**, mất O(k log k + n + k) thời gian và O(n + k) bộ nhớ cho kết quả mới.

Không có chiến lược nào luôn thắng: xây lại có thể lãng phí nếu chỉ đổi một bản ghi, còn cập nhật từng lần có thể tốn nhiều công nếu một lô lớn khiến nhiều phần tử bị dịch chuyển liên tục.

## 5. Ví dụ Python: cập nhật đơn lẻ và cập nhật theo lô

Đoạn code minh họa ba việc: xây dữ liệu có thứ tự, chèn từng phần tử, và gom dữ liệu rồi trộn. Cả hai cách đều trả về thứ tự tăng dần đúng; chúng khác ở cách phân bổ công việc.

```python
from bisect import insort
from heapq import merge

original = [8, 2, 5, 1, 9]
incoming = [7, 3, 6]

# Cách A: Xây ban đầu rồi cập nhật từng điểm.
ordered_a = sorted(original)       # O(n log n).
for value in incoming:
    insort(ordered_a, value)       # Mỗi lần O(n) do phải dịch phần tử.

# Cách B: Gom thay đổi, sắp xếp lô, trộn hai dãy.
ordered_b = sorted(original)       # O(n log n).
ordered_batch = sorted(incoming)  # O(k log k).
ordered_b = list(merge(ordered_b, ordered_batch))  # O(n + k).

assert ordered_a == ordered_b
print(ordered_b)                   # [1, 2, 3, 5, 6, 7, 8, 9]
```

`insort` có thể tìm chỉ số chèn bằng tìm kiếm nhị phân O(log n), nhưng **dịch chuyển phần tử sau vị trí chèn vẫn tốn O(n)**. Vì vậy, không được ghi chi phí cập nhật mảng sắp xếp là O(log n) chỉ vì dùng binary search.

Ở cách B, ví dụ tạo `sorted(original)` trong cả hai nhánh để so sánh cùng một đầu vào. Trong ứng dụng thật, nếu đã có `ordered` từ trước, chỉ tính chi phí tạo cấu trúc ban đầu **một lần**, rồi cộng chi phí của các lô cập nhật sau đó. Ngoài ra, cách B cần vùng nhớ cho bản kết quả mới; cách A thường cập nhật tại chỗ nhưng có thể phải mở rộng bộ đệm.

## 6. Một bài toán quyết định: trả chi phí sớm hay trả chi phí về sau?

Giả sử có hai phương án cho cùng chức năng và chi phí truy vấn giống nhau. Các số sau **chỉ là phép đo giả định để minh họa**, không phải hiệu năng chuẩn của bất kỳ thư viện nào.

| Khoản thời gian | Phương án A: xây kỹ, cập nhật nhanh | Phương án B: xây nhanh, cập nhật chậm |
|---|---:|---:|
| Xây dựng ban đầu | 2,0 giây | 0,1 giây |
| Một lần cập nhật | 0,002 giây | 0,010 giây |
| Tổng sau `u` lần cập nhật | `2 + 0,002u` giây | `0,1 + 0,010u` giây |

Phương án A bắt đầu có lợi khi:

```text
2 + 0,002u < 0,1 + 0,010u
1,9 < 0,008u
u > 237,5
```

Vì `u` là số nguyên, **từ 238 lần cập nhật**, phương án A có tổng thời gian thấp hơn theo mô hình này. Với 20 lần cập nhật, B có lợi hơn vì chưa hoàn vốn đầu tư xây dựng. Với 10.000 lần cập nhật, A có lợi rõ ràng hơn.

Cách tính tương tự dùng được khi so sánh chi phí của chỉ mục bảng băm, cây cân bằng, cache đã chuẩn bị sẵn hoặc định dạng dữ liệu để cập nhật nhanh. Nhưng cần bổ sung điều kiện thực tế:

1. Thời gian mỗi thao tác có thể thay đổi theo `n`, phân bố khóa, dung lượng cache và tần suất mở rộng.
2. Nếu tốc độ truy vấn khác nhau, đưa `q × Q` của từng phương án vào công thức.
3. Nếu dữ liệu được xây lại nhiều lần, cộng mọi lần xây lại chứ không chỉ lần đầu.
4. Nếu hệ thống có giới hạn thời gian phản hồi, cần xét độ trễ xấu nhất của từng thao tác, không chỉ tổng hoặc trung bình.
5. Nếu phương án cần nhiều bộ nhớ hơn mức cho phép, điểm hòa vốn về thời gian không đủ để chọn nó.

### 6.1. Đặc tả thao tác trước khi so sánh

Giả sử ứng dụng quản lý các phiên xử lý công việc. Câu “cập nhật tác vụ” có thể chỉ nhiều việc khác nhau:

- Đổi trạng thái theo ID → bảng băm thường phù hợp để định vị theo khóa.
- Đổi ưu tiên rồi liên tục lấy tác vụ có ưu tiên thấp nhất → cần heap hoặc hàng đợi ưu tiên có cơ chế xử lý thay đổi khóa.
- Đổi thời hạn và liệt kê mọi tác vụ trong khoảng thời gian → cây tìm kiếm cân bằng hoặc chỉ mục theo thứ tự có thể hữu ích.
- Thêm quan hệ phụ thuộc giữa hai tác vụ → một thao tác trên đồ thị; chi phí phụ thuộc biểu diễn cạnh.

Phải làm rõ **truy cập dữ liệu để sửa bằng cách nào**. Nếu không biết ID hay vị trí, chi phí tìm phần tử có thể lớn hơn chi phí ghi giá trị.

## 7. Cập nhật từng phần, rebuild định kỳ hay chia lô?

Ba chiến lược phổ biến cho dữ liệu thay đổi liên tục:

| Chiến lược | Phù hợp khi | Đánh đổi |
|---|---|---|
| **Cập nhật ngay (incremental)** | Truy vấn phải thấy dữ liệu mới ngay; mỗi thay đổi có thể xử lý cục bộ. | Có thể cần duy trì nhiều chỉ mục và bất biến; cập nhật phức tạp hơn. |
| **Gom lô rồi xử lý (batch)** | Có nhiều thay đổi, có thể xử lý ở các mốc thời gian; thao tác hàng loạt tận dụng thuật toán tốt. | Dữ liệu trong cấu trúc phục vụ truy vấn có thể trễ nếu chưa nhập lô. |
| **Tái xây dựng định kỳ (periodic rebuild)** | Cấu trúc khó sửa từng phần hoặc chất lượng cấu trúc suy giảm sau nhiều thay đổi. | Tốn thời gian và bộ nhớ đỉnh ở lần rebuild; cần quản lý tính nhất quán giữa các phiên bản. |

Một cấu trúc có thể kết hợp các cách. Chẳng hạn hệ thống ghi sự kiện mới vào một vùng tạm, cập nhật bảng băm tra nhanh theo ID, rồi tái xây dựng chỉ mục thứ tự theo các đợt. Việc này đòi hỏi chính sách rõ ràng: trước khi rebuild, truy vấn phải đọc cả vùng chính và vùng tạm, hoặc chấp nhận dữ liệu trễ theo đặc tả.

Khi rebuild trên một bản sao rồi đổi tham chiếu sang phiên bản mới, hãy tính thêm **bộ nhớ đỉnh**: có lúc phiên bản cũ và mới cùng tồn tại. Nếu nhiều người dùng đang đọc phiên bản cũ, còn phải thiết kế lúc nào bản cũ được phép giải phóng.

## 8. Dùng phép phân tích khấu hao để tránh đánh giá sai

### 8.1. Mảng động và các lần tăng sức chứa

Một mảng động giả định tăng `capacity` gấp đôi khi đầy. Khi lần lượt thêm `n` phần tử, các lần phải sao chép có kích thước gần như:

```text
1, 2, 4, 8, 16, ..., tối đa nhỏ hơn n.
```

Tổng số phần tử đã sao chép bởi những lần tăng này nhỏ hơn khoảng `2n`. Cộng với `n` lần ghi phần tử mới, tổng công để xây mảng từ rỗng vẫn là O(n), nên mỗi lần thêm có chi phí O(1) **khấu hao**.

Phân tích này phụ thuộc **chính sách tăng theo cấp số nhân**. Nếu mỗi lần đầy chỉ tăng capacity thêm một ô, tổng chi phí sao chép cho `n` lần thêm có thể là:

```text
1 + 2 + 3 + ... + (n - 1) = n(n - 1) / 2 = Θ(n²)
```

Do đó, không thể gán chi phí khấu hao O(1) cho mọi cài đặt “mảng động” nếu chưa biết chiến lược tăng dung lượng.

### 8.2. Bảng băm và rehash

Bảng băm thường theo dõi **hệ số tải**:

```text
load_factor = number_of_entries / number_of_buckets
```

Khi tải vượt ngưỡng do cài đặt chọn, bảng có thể cấp phát nhiều bucket hơn và phân phối lại `n` mục, khiến một lần cập nhật có chi phí O(n). Nếu sức chứa tăng theo chiến lược phù hợp, các lần rehash đủ thưa để tổng chi phí của nhiều lần chèn vẫn O(n) kỳ vọng/khấu hao dưới giả định băm thích hợp.

Nếu khóa có giá trị băm thay đổi khi đang nằm trong bảng, việc tìm và xóa theo khóa có thể không còn hoạt động đúng. Đây là một **bất biến về khóa**, không chỉ vấn đề hiệu năng. Tương tự, bảng băm cần quản lý va chạm khóa theo cơ chế của nó: không được giả định hai khóa có cùng hash là cùng một khóa.

## 9. Trường hợp áp dụng trong các cấu trúc thường học

### 9.1. Dữ liệu đọc nhiều, ít sửa

Có một tập khóa gần như không thay đổi, phục vụ tra cứu liên tục. Xây bảng băm O(n) kỳ vọng rồi truy vấn O(1) kỳ vọng có thể phù hợp với tra cứu bằng khóa. Nếu cần truy vấn khoảng `[a, b]` hoặc duyệt theo thứ tự, một cây cân bằng hoặc mảng đã sắp xếp có thể đáp ứng tốt hơn, dù chi phí xây dựng ban đầu khác.

**Câu hỏi quyết định:** truy vấn theo ID, theo thứ tự hay theo khoảng? Số lần đọc đủ nhiều để bù thời gian lập chỉ mục không?

### 9.2. Luồng sự kiện tăng liên tục

Hệ thống liên tục nhận sự kiện mới ở cuối danh sách. Mảng động với `append` thường dễ dùng, truy cập theo chỉ số nhanh, tổng thời gian thêm `n` sự kiện O(n) khấu hao. Nếu chỉ giữ `k` sự kiện gần nhất, **ring buffer dung lượng cố định** có thể cập nhật O(1) và dùng O(k) bộ nhớ, tránh giữ toàn bộ lịch sử.

**Câu hỏi quyết định:** phải giữ mọi sự kiện hay chỉ cửa sổ mới nhất? Có cần chèn vào giữa không?

### 9.3. Hàng đợi ưu tiên

Có sẵn một triệu công việc và mỗi lần lấy công việc ưu tiên nhất. Xây heap hàng loạt O(n) tiết kiệm hơn cận O(n log n) của chèn tuần tự; sau đó `pop` và `push` là O(log n). Nếu yêu cầu thay đổi ưu tiên theo ID rất thường xuyên, phải tính thêm chỉ mục tìm ID hoặc cơ chế đánh dấu bản ghi cũ vô hiệu; cấu trúc heap đơn thuần không giải quyết thao tác này trong O(log n) khi chưa biết vị trí.

**Câu hỏi quyết định:** ưu tiên được đặt một lần hay chỉnh nhiều lần? Cần lấy min, tìm theo ID hay cả hai?

### 9.4. Đồ thị liên tục thay đổi cạnh

Với mạng thưa có `E` nhỏ hơn đáng kể `V²`, danh sách kề thường tiết kiệm bộ nhớ O(V + E). Thêm cạnh có thể rẻ, nhưng tìm và xóa cạnh trong danh sách kề dạng list có thể phải quét. Với đồ thị dày hoặc yêu cầu kiểm tra cạnh theo cặp đỉnh rất thường xuyên, ma trận kề có O(1) cho kiểm tra và thay trạng thái cạnh, đổi lại O(V²) bộ nhớ và chi phí khởi tạo.

**Câu hỏi quyết định:** số đỉnh có thay đổi không, đồ thị thưa hay dày, truy vấn phổ biến là liệt kê hàng xóm hay kiểm tra một cạnh cụ thể?

### 9.5. Dữ liệu có nhiều phiên bản lịch sử

Một cấu trúc **bất biến bền vững (persistent)** cho phép giữ phiên bản trước sau cập nhật. Trong cây cân bằng bất biến, một cập nhật có thể tạo O(log n) nút mới dọc đường đi và chia sẻ các nhánh còn lại, thay vì sao chép tất cả `n` phần tử. Tuy vậy, giữ nhiều phiên bản sẽ giữ các nút được tham chiếu trong bộ nhớ.

**Câu hỏi quyết định:** cần undo, so sánh snapshot hay truy vấn lịch sử? Chấp nhận thêm bộ nhớ bao nhiêu, và khi nào giải phóng các phiên bản cũ?

## 10. Phương pháp lựa chọn có kiểm chứng

Khi đánh giá một cấu trúc dữ liệu cho bài toán thực tế, hãy thực hiện tuần tự:

1. **Đặc tả dữ liệu đầu vào:** xác định `n₀`, giới hạn tối đa, mức tăng trưởng, loại khóa, khả năng có phần tử trùng, thứ tự đầu vào và tính thưa/dày nếu là đồ thị.
2. **Liệt kê thao tác:** ghi rõ thêm/xóa ở đâu, cập nhật theo ID hay theo chỉ số, có duy trì thứ tự hay không, truy vấn nào phải hỗ trợ.
3. **Ước lượng tần suất:** số truy vấn và số cập nhật trên một khoảng thời gian, tỷ lệ cập nhật từng phần so với các đợt cập nhật lớn.
4. **Viết invariant:** mảng sắp xếp phải duy trì thứ tự, heap phải thỏa quan hệ cha–con, cây phải thỏa quy tắc tìm kiếm/cân bằng, bảng băm phải giữ tính nhất quán khóa và bucket.
5. **Tính chi phí xây dựng:** dùng thuật toán hàng loạt nếu có; đưa cả bước chuẩn bị như sắp xếp, phân bổ, lập chỉ mục vào tính toán.
6. **Tính chi phí cập nhật và truy vấn:** nêu rõ worst-case, expected hoặc amortized; cộng thêm chi phí tìm vị trí và sửa các chỉ mục phụ.
7. **Đánh giá bộ nhớ:** phân biệt bộ nhớ thường dùng và đỉnh lúc mở rộng/rebuild; xét các phiên bản cũ còn giữ.
8. **Kiểm tra với dữ liệu đại diện:** đo thời gian xây, phân vị độ trễ cập nhật, thời gian truy vấn, số lần cấp phát lại và dung lượng lớn nhất. Cần đo cả sau khi dữ liệu tăng, không chỉ lúc ban đầu.

### 10.1. Bảng quyết định mẫu

Giả sử ứng dụng cần chọn giữa **mảng có thứ tự**, **bảng băm** và **cây cân bằng** để lưu các khóa:

| Tiêu chí | Mảng đã sắp xếp | Bảng băm | Cây tìm kiếm cân bằng |
|---|---|---|---|
| Xây từ `n` khóa chưa sắp xếp | Sắp xếp O(n log n). | O(n) kỳ vọng. | Chèn lần lượt O(n log n). |
| Tìm theo khóa | O(log n). | O(1) kỳ vọng. | O(log n). |
| Thêm/xóa khóa | O(n) do dịch chuyển. | O(1) kỳ vọng, có lần rehash chậm. | O(log n). |
| Duyệt theo thứ tự tăng dần | O(n). | Thường phải sắp xếp hoặc duy trì chỉ mục phụ. | O(n) khi duyệt trung thứ tự. |
| Phù hợp nổi bật | Ít cập nhật, truy vấn nhị phân/theo thứ tự, tận dụng bộ nhớ liên tục. | Tra cứu/cập nhật thường xuyên theo khóa. | Vừa cập nhật thường xuyên vừa cần thứ tự/khoảng. |

Bảng này chỉ xem xét **một chỉ mục theo khóa**. Nếu ứng dụng đồng thời cần truy vấn min, tra theo ID và sắp theo thời gian, có thể phải phối hợp nhiều cấu trúc và tính công **duy trì tất cả cấu trúc phụ** ở mỗi lần thay đổi.

## 11. Những sai lầm thường gặp

- **Chỉ nhìn chi phí xây dựng:** một cấu trúc xây O(n) chưa chắc tối ưu nếu cập nhật tiếp theo liên tục O(n).
- **Chỉ nhìn một thao tác cập nhật:** bỏ qua chi phí ban đầu O(n log n), chi phí truy vấn hoặc những lần rebuild O(n).
- **Đánh đồng expected với worst-case:** tra bảng băm O(1) kỳ vọng không có nghĩa mọi lần tra luôn nhanh như nhau.
- **Đánh đồng binary search với chèn nhanh:** tìm chỗ chèn O(log n) trong mảng sắp xếp, nhưng dời phần tử vẫn O(n).
- **Quên chi phí định vị phần tử:** xóa nút danh sách liên kết đã biết là O(1) trong điều kiện phù hợp, nhưng tìm nút có thể O(n).
- **Quên chi phí duy trì invariant:** thay khóa trong cây hoặc ưu tiên trong heap không thể coi như ghi tùy ý một giá trị rồi bỏ qua việc sắp xếp lại.
- **Quên bộ nhớ đỉnh:** rebuild có thể cần đồng thời cả cấu trúc cũ, cấu trúc mới và vùng trung gian.
- **Tối ưu sai khối lượng công việc:** hệ thống chỉ cập nhật một lần mỗi tháng khác hẳn hệ thống cập nhật hàng nghìn lần mỗi giây, dù lưu cùng loại dữ liệu.

## 12. Tự kiểm tra

**Câu 1.** Có `n` giá trị ưu tiên từ đầu. Tại sao nên xem xét `heapify` thay vì `n` lần `heappush`?

**Đáp án:** Với binary heap, `heapify` có O(n) thời gian; thêm lần lượt có cận O(n log n). Hai cách cùng tạo heap hợp lệ, nhưng cách dựng hàng loạt có cận tốt hơn khi toàn bộ dữ liệu đã sẵn.

**Câu 2.** Trong mảng đã sắp xếp, tìm vị trí chèn bằng binary search O(log n). Vậy chi phí chèn là O(log n) đúng không?

**Đáp án:** Không. Phải dịch chuyển một đoạn dữ liệu, trong trường hợp xấu nhất mất O(n). Tổng chi phí vẫn O(n).

**Câu 3.** Vì sao một lần chèn bảng băm có thể mất O(n), dù ta thường nói chèn O(1)?

**Đáp án:** Bảng có thể cần rehash toàn bộ dữ liệu khi mở rộng hoặc gặp tình huống xung đột bất lợi. O(1) thường chỉ là kỳ vọng/khấu hao dưới những giả định phù hợp.

**Câu 4.** Đồ thị có rất nhiều đỉnh nhưng rất ít cạnh và thường bổ sung cạnh mới. Nên xem xét kiểu biểu diễn nào trước?

**Đáp án:** Danh sách kề vì bộ nhớ thường O(V + E) và thêm cạnh có thể O(1) khấu hao khi không cần kiểm tra trùng. Nhưng nếu thường xuyên kiểm tra có cạnh giữa một cặp đỉnh hay không, phải cân nhắc cấu trúc tập hợp kề hoặc ma trận kề.

**Câu 5.** Khi nào một phương án có xây dựng ban đầu chậm hơn vẫn có thể tốt hơn?

**Đáp án:** Khi tổng lợi ích của các lần cập nhật và truy vấn sau đó lớn hơn phần thời gian xây thêm, đồng thời không vi phạm các ràng buộc về bộ nhớ và độ trễ xấu nhất.

**Câu 6.** Có thể khẳng định danh sách liên kết luôn xây O(n) không?

**Đáp án:** Không nếu thuật toán ngây thơ thêm cuối bằng cách quét từ `head` đến `tail` mỗi lần; tổng thời gian có thể O(n²). Khi duy trì con trỏ `tail` và cập nhật nhất quán, việc nối cuối từng nút mới có thể O(1), cho tổng O(n).

## Ghi nhớ

**Chi phí của cấu trúc dữ liệu là chi phí suốt vòng đời.** Cần tính riêng xây dựng ban đầu, cập nhật, truy vấn, tái xây dựng và bộ nhớ. Thuật toán xây hàng loạt đôi khi tốt hơn thực hiện từng cập nhật đơn lẻ, như `heapify` O(n) so với thêm lần lượt O(n log n) cận trên. Mặt khác, bảo trì cấu trúc sau từng lần cập nhật có thể rẻ hơn rất nhiều so với xây lại toàn bộ.

Hãy xuất phát từ thao tác mà ứng dụng thực sự cần, xác định bất biến phải duy trì, ước lượng tần suất đọc/ghi và sự thay đổi kích thước, rồi so sánh **tổng chi phí** theo những giả định được ghi rõ.
