# So sánh cấu trúc theo nhu cầu decrease-key, meld và chi phí cấp phát

Một hàng đợi ưu tiên thường được cài đặt bằng heap nhị phân vì `push` và `extract-min` đều có thời gian `O(log n)`, còn phần tử nhỏ nhất luôn nằm ở gốc. Nhưng không phải bài toán nào cũng chỉ thêm và lấy phần tử. Thuật toán đường đi ngắn nhất có thể phải **giảm độ ưu tiên** của một phần tử đã nằm trong hàng đợi (*decrease-key*); hệ thống xử lý phân tán có thể cần **ghép hai hàng đợi** (*meld*); một ứng dụng nhúng có thể quan tâm đến số lần cấp phát bộ nhớ và tính liên tục của dữ liệu.

Khi các thao tác này chiếm tỷ trọng lớn, lựa chọn heap có thể thay đổi. Heap nhị phân dạng mảng thường có locality tốt và chi phí cấp phát thấp. Heap có chỉ mục hỗ trợ tìm phần tử để decrease-key. Heap nhiều nhánh giảm chiều cao. Binomial heap, Fibonacci heap và pairing heap hỗ trợ meld theo cách khác nhau, nhưng thường dùng nhiều nút và con trỏ hơn.

Bài học thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **so sánh cấu trúc theo nhu cầu decrease-key, meld và chi phí cấp phát**, gồm hợp đồng thao tác, các loại heap, độ phức tạp khấu hao, locality, quản lý handle và lựa chọn theo workload.

Sau bài học, bạn có thể:

- Phân biệt `decrease-key`, `update-priority`, `extract-min` và `meld`.
- Giải thích vì sao decrease-key hiệu quả cần handle hoặc bản đồ từ ID sang vị trí.
- So sánh binary heap, indexed binary heap, d-ary heap, binomial heap, Fibonacci heap và pairing heap.
- Phân biệt cận worst-case với cận amortized.
- Đánh giá đánh đổi giữa số phép so sánh, số lần cấp phát, bộ nhớ phụ và cache locality.
- Giải thích cách dùng lazy duplicates khi thư viện heap không có decrease-key.
- Chọn cấu trúc phù hợp cho Dijkstra, lịch công việc, ghép luồng sự kiện và workload nhiều thao tác cập nhật.

## 1. Hàng đợi ưu tiên có những thao tác nào?

Hàng đợi ưu tiên lưu các phần tử cùng một quy tắc so sánh. Với min-priority queue, phần tử có khóa nhỏ nhất được lấy trước; với max-priority queue, phần tử có khóa lớn nhất được lấy trước.

Một giao diện thường gặp:

| Thao tác | Ý nghĩa |
| --- | --- |
| `insert(x)` / `push(x)` | Thêm phần tử mới |
| `find-min()` / `peek()` | Xem phần tử nhỏ nhất mà không xóa |
| `extract-min()` / `pop()` | Lấy và loại bỏ phần tử nhỏ nhất |
| `decrease-key(h, k)` | Giảm khóa của phần tử được tham chiếu bởi handle `h` |
| `meld(A, B)` | Ghép hai hàng đợi thành một hàng đợi chứa mọi phần tử |
| `delete(h)` | Xóa phần tử được tham chiếu bởi handle |

`decrease-key` và `meld` không phải lúc nào cũng cần. Nếu ứng dụng chỉ gọi `push`, `peek`, `pop`, một binary heap đơn giản thường đã đủ.

### 1.1. Decrease-key là gì?

Trong min-heap, khóa nhỏ hơn có ưu tiên cao hơn. `decrease-key(h, new_key)` thay khóa hiện tại của một phần tử bằng khóa nhỏ hơn:

`new_key <= old_key`.

Sau khi giảm khóa, phần tử có thể cần đi lên để khôi phục heap-order property. Với max-heap, thao tác đối xứng là tăng khóa (*increase-key*).

Ví dụ:

```text
Min-heap ban đầu:

              4
            /   \
           8     6
          / \
         12  10

Giảm khóa của phần tử 12 xuống 2:

              4
            /   \
           8     6
          / \
          2  10

Đẩy 2 lên:

              2
            /   \
           4     6
          / \
         8  10
```

Khóa mới không nhất thiết được đưa thẳng lên gốc; nó đi lên cho đến khi cha có khóa không lớn hơn nó hoặc nó đã ở gốc.

### 1.2. Vì sao phải biết vị trí phần tử?

Nếu chỉ có một heap nhị phân dạng mảng, ta biết cách sift-up khi đã có chỉ số phần tử. Nhưng nếu chỉ biết ID của công việc cần giảm ưu tiên, ta phải tìm nó trong mảng.

- Không có chỉ mục phụ: tìm ID tốn `O(n)`, sau đó sift-up `O(log n)`.
- Có bản đồ `ID -> array_index`: tìm vị trí `O(1)` trung bình, rồi sift-up `O(log n)`.
- Có handle trỏ đến nút trong heap dạng con trỏ: có thể truy cập nút trực tiếp, nhưng vẫn cần cấu trúc liên kết để sửa heap.

Vì vậy, độ phức tạp `O(log n)` thường được trích dẫn cho decrease-key ngầm giả định rằng ta **đã có handle hoặc vị trí** của phần tử.

### 1.3. Meld là gì?

`meld(A, B)` ghép hai hàng đợi ưu tiên thành một hàng đợi chứa toàn bộ phần tử của cả hai. Ví dụ:

```text
A = {2, 8, 11}
B = {1, 5, 9}

meld(A, B) -> {1, 2, 5, 8, 9, 11}
find-min() -> 1
```

Kết quả là một **hàng đợi ưu tiên hợp lệ**; không có nghĩa mảng nội bộ phải được sắp xếp tăng dần. API cần quy định `A` và `B` có bị tiêu thụ sau khi ghép hay không, các handle cũ còn hiệu lực ra sao và hai heap có dùng cùng comparator hay không.

Meld hữu ích khi:

- Ghép lịch sự kiện của hai bộ mô phỏng.
- Hợp nhất công việc từ hai worker hoặc hai vùng dữ liệu.
- Ghép các tập ứng viên trong thuật toán đồ thị.
- Kết hợp hàng đợi cục bộ thành hàng đợi lớn hơn.

## 2. Binary heap: lựa chọn mặc định cho nhiều ứng dụng

Binary heap thường lưu trong một mảng theo thứ tự level-order. Với mảng zero-based:

- Cha của chỉ số `i>0`: `(i-1)//2`.
- Con trái: `2*i+1`.
- Con phải: `2*i+2`.

Nó giữ hai bất biến:

1. Hình dạng cây nhị phân hoàn chỉnh.
2. Trong min-heap, khóa cha không lớn hơn khóa con.

### 2.1. Chi phí thao tác

| Thao tác | Binary heap dạng mảng |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(log n)` nếu có sẵn dung lượng; `O(log n)` amortized với mảng động |
| `extract-min` | `O(log n)` |
| `decrease-key` khi đã biết chỉ số | `O(log n)` |
| `decrease-key` chỉ biết ID, không có map | `O(n)` để tìm + `O(log n)` để sửa |
| `meld` | `O(n+m)` nếu ghép mảng rồi heapify lại |

Nếu mảng có sẵn dung lượng, insert gồm append và sift-up. Với mảng động, append có chi phí `O(1)` khấu hao; một lần tăng dung lượng có thể cần sao chép `O(n)` phần tử.

### 2.2. Vì sao meld không rẻ?

Hai mảng heap riêng lẻ không thể chỉ nối đuôi rồi coi là một heap:

```text
A = [2, 8, 5]      B = [1, 7, 3]

Nối mảng:
[2, 8, 5, 1, 7, 3]

Mảng kết quả chưa chắc thỏa quan hệ cha-con.
```

Một cách tổng quát là tạo mảng chứa cả `n+m` phần tử rồi chạy bottom-up heapify. Thuật toán heapify Floyd có thời gian `O(n+m)`, nên meld theo cách này tốn tuyến tính theo tổng số phần tử.

Nếu chỉ ghép hai heap rất nhỏ, chi phí này không đáng kể. Nếu thường xuyên ghép các heap lớn, cấu trúc có meld rẻ có thể phù hợp hơn.

### 2.3. Chi phí bộ nhớ và locality

Binary heap dạng mảng có các ưu điểm thực tế:

- Phần tử nằm liên tục hoặc gần liên tục trong vùng nhớ.
- Không cần lưu hai con trỏ con và một con trỏ cha trong mỗi nút.
- Duyệt cha/con dùng phép tính chỉ số.
- Ít cấp phát đối tượng riêng lẻ; tận dụng cache tốt.
- Có thể dùng mảng cấp phát trước để tránh resize trong đoạn thời gian quan trọng.

Nhược điểm:

- Mảng động đôi khi phải cấp phát lại và sao chép.
- Meld không rẻ.
- Muốn decrease-key theo ID phải duy trì chỉ mục vị trí và cập nhật nó sau mọi lần swap.
- Handle dựa trên chỉ số có thể mất hiệu lực nếu phần tử bị di chuyển mà map không được cập nhật.

## 3. Indexed binary heap: thêm decrease-key bằng bản đồ vị trí

**Indexed binary heap** là binary heap kèm một bảng ánh xạ từ định danh phần tử sang chỉ số hiện tại trong mảng. Ví dụ:

```text
items:
index  0          1          2          3
      (A, 2)     (B, 5)     (C, 4)     (D, 9)

position:
A -> 0
B -> 1
C -> 2
D -> 3
```

Khi swap hai phần tử, phải cập nhật cả hai mục trong `position`. Nếu quên cập nhật map, lần decrease-key sau có thể sửa nhầm phần tử.

### 3.1. Cách hoạt động

Giả sử mỗi phần tử có ID duy nhất:

1. `insert(id, key)`: append `(key,id)` và ghi `position[id]`.
2. `swap(i,j)`: đổi hai phần tử trong mảng, sau đó cập nhật vị trí của hai ID.
3. `decrease-key(id,new_key)`: tra `i=position[id]`, giảm khóa, rồi sift-up từ `i`.
4. `extract-min()`: xóa gốc, đưa phần tử cuối lên gốc, cập nhật map rồi sift-down.

Pseudocode:

```text
DECREASE_KEY(id, new_key):
    i = position[id]
    assert new_key <= items[i].key
    items[i].key = new_key
    SIFT_UP(i)

SWAP(i, j):
    swap(items[i], items[j])
    position[items[i].id] = i
    position[items[j].id] = j
```

### 3.2. Độ phức tạp và chi phí

| Thao tác | Indexed binary heap |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(log n)` |
| `extract-min` | `O(log n)` |
| `decrease-key` theo ID | `O(log n)` |
| `meld` | `O(n+m)` nếu dựng lại heap và map |
| Bộ nhớ phụ | `O(n)` cho map |

Indexed heap vẫn giữ locality tốt cho mảng phần tử, nhưng thêm chi phí map và cập nhật map ở mỗi lần swap. Nếu ID là số nguyên nhỏ, một mảng vị trí có thể nhanh và gọn hơn hash map. Nếu ID thưa hoặc phức tạp, hash map tiện hơn nhưng có thêm chi phí băm và cấp phát.

**Khi nào chọn?** Khi cần decrease-key rõ ràng, số phần tử đang chờ có giới hạn hợp lý và muốn giữ lợi thế mảng liên tục của binary heap.

## 4. D-ary heap: tăng số con để giảm chiều cao

Binary heap có hai con mỗi nút. D-ary heap tổng quát hóa thành heap có tối đa `d` con mỗi nút. Khi `d=2`, ta trở lại binary heap.

Với mảng zero-based:

- Cha của chỉ số `i>0`: `(i-1)//d`.
- Các con của nút `i`: từ `d*i+1` đến `d*i+d`, bỏ qua chỉ số vượt quá cuối mảng.

Ví dụ 4-ary heap:

```text
                    1
          /     /     \     \
         4     2       7     3
       / | \   ...

Một nút có thể có tối đa 4 con.
```

### 4.1. Vì sao d-ary heap có thể giúp decrease-key?

Chiều cao cây có fan-out `d` xấp xỉ:

`h = O(log_d n)`.

Decrease-key chỉ đi lên theo một đường nên:

`decrease-key = O(log_d n)`.

Khi `d` lớn hơn, chiều cao giảm. Một phần tử phải đi qua ít mức hơn để tới gốc.

### 4.2. Đổi lại, extract-min tốn nhiều phép so sánh hơn

Khi xóa gốc, ta thường đưa phần tử cuối lên gốc rồi sift-down. Ở mỗi mức, phải tìm con có ưu tiên cao nhất trong tối đa `d` con để biết nên đổi chỗ với ai.

Do đó:

- `insert`: `O(log_d n)` cho sift-up; amortized cùng cận với mảng động.
- `decrease-key`: `O(log_d n)` khi có vị trí.
- `extract-min`: `O(d log_d n)` worst-case.
- `find-min`: `O(1)`.
- `meld`: thường `O(n+m)` nếu rebuild như binary heap.

### 4.3. Chọn d theo workload

Nếu workload gọi decrease-key rất nhiều nhưng extract-min ít hơn, tăng `d` có thể giảm số mức phải đi lên. Nếu extract-min chiếm phần lớn, việc quét nhiều con tại mỗi mức có thể làm thao tác lấy phần tử chậm hơn.

Ví dụ:

| Workload | Hướng thử nghiệm |
| --- | --- |
| Nhiều decrease-key, ít extract-min | Thử d-ary heap với `d` lớn hơn 2 |
| Nhiều extract-min, ít update | Binary heap có thể có lợi nhờ ít con phải so sánh |
| Phần tử và comparator nặng | Đo số lần so sánh, không chỉ số mức |
| Cache là giới hạn chính | D-ary dạng mảng vẫn giữ locality tốt; chọn `d` bằng benchmark |

Không có một giá trị `d` tối ưu cho mọi chương trình. Cần đo tỷ lệ thao tác, chi phí comparator, kích thước phần tử và hành vi cache trên workload thực.

## 5. Binomial heap: ghép bằng cách hợp nhất các cây

Binomial heap là một tập các cây binomial. Mỗi cây có cấu trúc được định nghĩa đệ quy:

- Cây `B0` có một nút.
- Cây `Bk` được tạo bằng cách ghép hai cây `B(k-1)`, cho gốc của cây này trở thành con của gốc cây kia.
- Cây `Bk` có `2^k` nút và gốc có bậc `k`.

Một binomial heap có tối đa một cây ở mỗi bậc. Các cây được sắp theo bậc tăng dần trong danh sách gốc. Với min-heap, khóa gốc của mỗi cây không lớn hơn khóa của các nút con.

### 5.1. Meld giống phép cộng nhị phân

Ghép hai binomial heap giống cộng hai số nhị phân:

- Hai cây cùng bậc được link thành một cây bậc lớn hơn.
- Gốc có khóa nhỏ hơn trở thành gốc mới.
- Cây được link tạo ra một “carry” sang bậc tiếp theo.

Ví dụ ghép hai cây `B2` tạo thành một cây `B3`:

```text
       root A                 root nhỏ hơn
       B2          +          B2
          \                    \
        link hai gốc cùng bậc -> B3

Gốc có khóa nhỏ hơn giữ vai trò cha.
```

Vì một heap có `O(log n)` bậc khác nhau, meld cần tối đa `O(log n)` bước xử lý danh sách cây.

### 5.2. Độ phức tạp

| Thao tác | Binomial heap |
| --- | --- |
| `find-min` | `O(log n)` nếu quét danh sách gốc; `O(1)` nếu duy trì con trỏ min |
| `insert` | `O(log n)` worst-case bằng meld với heap một nút |
| `meld` | `O(log n)` worst-case |
| `extract-min` | `O(log n)` worst-case |
| `decrease-key` | `O(log n)` worst-case với handle đến nút |

Một số cài đặt duy trì con trỏ min để `find-min` là `O(1)`; đổi lại phải cập nhật con trỏ này sau các thao tác làm thay đổi danh sách gốc.

### 5.3. Đánh đổi

Binomial heap hỗ trợ meld hiệu quả hơn binary heap rebuild. Nhưng mỗi nút thường là một đối tượng có con trỏ cha/con/anh em; thao tác link cần thay đổi liên kết và quản lý ownership. Bộ nhớ không liên tục như mảng, nên có thể kém cache locality và tăng chi phí cấp phát.

**Khi nào chọn?** Khi meld là thao tác quan trọng, muốn có cận worst-case logarithm tương đối dễ phân tích và chấp nhận cấu trúc con trỏ.

## 6. Fibonacci heap: decrease-key và meld khấu hao rất rẻ

Fibonacci heap là một họ heap dạng rừng cây có cấu trúc linh hoạt. Các cây được nối trong danh sách gốc hai chiều; mỗi nút lưu con trỏ cha, danh sách con, bậc và cờ đánh dấu. Khác với binomial heap, Fibonacci heap trì hoãn nhiều công việc cấu trúc cho tới khi extract-min.

### 6.1. Ý tưởng cốt lõi

- `insert`: tạo một nút đơn và nối nó vào danh sách gốc.
- `meld`: nối hai danh sách gốc và cập nhật con trỏ min.
- `decrease-key`: giảm khóa; nếu vi phạm quan hệ với cha, cắt nút ra thành gốc và có thể thực hiện cascading cuts.
- `extract-min`: loại bỏ gốc nhỏ nhất, đưa các con của nó lên danh sách gốc, sau đó hợp nhất các cây cùng bậc (*consolidation*).

Do insert và meld trì hoãn việc hợp nhất cây, hai thao tác này rất rẻ về mặt khấu hao.

### 6.2. Cận amortized chuẩn

| Thao tác | Fibonacci heap |
| --- | --- |
| `find-min` | `O(1)` worst-case nếu giữ con trỏ min |
| `insert` | `O(1)` amortized |
| `meld` | `O(1)` amortized |
| `decrease-key` | `O(1)` amortized |
| `extract-min` | `O(log n)` amortized |

**Amortized** không có nghĩa mỗi lần gọi đều tốn thời gian hằng số. Một thao tác có thể đắt; phân tích khấu hao chứng minh tổng chi phí của một chuỗi thao tác bị chặn theo tổng số thao tác.

Trong một lần decrease-key, cascading cuts có thể phải cắt nhiều nút; extract-min có thể phải hợp nhất nhiều cây. Cận khấu hao được tính trên toàn chuỗi thao tác và dùng một hàm thế năng để tính phần công việc đã tích lũy.

### 6.3. Vì sao Fibonacci heap có lợi cho một số thuật toán đồ thị?

Nếu thuật toán gọi decrease-key rất nhiều so với extract-min, cận `O(1)` amortized của decrease-key có thể giảm tổng số thao tác tiệm cận. Dijkstra là ví dụ kinh điển:

- Với indexed binary heap: `O((V+E) log V)`.
- Với Fibonacci heap: `O(E + V log V)` amortized.

`V` là số đỉnh, `E` là số cạnh. Cải thiện này có ý nghĩa trong phân tích lý thuyết, đặc biệt khi đồ thị dày.

### 6.4. Chi phí thực tế

Fibonacci heap phức tạp hơn binary heap:

- Nhiều con trỏ và metadata cho mỗi nút.
- Nhiều thao tác cắt/nối liên kết.
- Cấp phát từng nút hoặc dùng pool allocator.
- Locality thường kém hơn mảng liên tục.
- Khó triển khai, kiểm thử và bảo trì hơn.

Vì thế, cận amortized tốt không tự động làm Fibonacci heap nhanh hơn trong ứng dụng thực tế. Cần đo chi phí cấp phát, cache miss, comparator và tỷ lệ decrease-key/extract-min.

## 7. Pairing heap: cấu trúc con trỏ đơn giản hơn

Pairing heap là heap dạng cây nhiều nhánh, thường chỉ cần một nút cha và danh sách con. Thao tác meld nối hai heap bằng cách so sánh hai gốc rồi đưa gốc lớn hơn xuống làm con của gốc nhỏ hơn.

### 7.1. Ý tưởng thao tác

- `find-min`: đọc gốc.
- `insert`: meld heap hiện tại với một nút đơn.
- `meld`: so sánh hai gốc và nối một gốc làm con của gốc nhỏ hơn.
- `delete-min`: bỏ gốc, sau đó ghép các cây con của nó theo các lượt (*pairing passes*).
- `decrease-key`: cắt nút khỏi cha nếu cần, rồi meld nút đó trở lại với gốc.

### 7.2. Cận và lưu ý

| Thao tác | Pairing heap |
| --- | --- |
| `find-min` | `O(1)` |
| `insert` | `O(1)` amortized |
| `meld` | `O(1)` amortized |
| `delete-min` | `O(log n)` amortized trong phân tích chuẩn |
| `decrease-key` | Phân tích phụ thuộc biến thể và mô hình; không nên mặc định có cùng bảo đảm `O(1)` amortized như Fibonacci heap |

Pairing heap thường hấp dẫn vì mã cài đặt ngắn hơn Fibonacci heap và có thể hoạt động tốt trong thực nghiệm. Tuy nhiên, giới hạn lý thuyết cho decrease-key tinh tế hơn và phụ thuộc biến thể. Nếu yêu cầu hiệu năng có chứng minh cho decrease-key, hãy kiểm tra đúng biến thể và nguồn bảo đảm của thư viện.

### 7.3. Đánh đổi

Pairing heap có meld tự nhiên và thao tác con trỏ tương đối đơn giản, nhưng vẫn phải cấp phát nút, quản lý danh sách con và chịu chi phí locality. Nó là lựa chọn đáng benchmark khi cần meld thường xuyên mà Fibonacci heap quá phức tạp.

## 8. Bảng so sánh tổng hợp

Bảng sau dùng cận chuẩn cho các cấu trúc nêu trên. `n` và `m` là số phần tử của hai heap đầu vào; các cận có ghi **amortized** là cận khấu hao. Các cận decrease-key giả định đã có handle hợp lệ đến phần tử; với heap mảng, cần biết chỉ số hoặc có index map.

| Cấu trúc | Find-min | Insert | Extract-min | Decrease-key | Meld |
| --- | --- | --- | --- | --- | --- |
| Binary heap | `O(1)` | `O(log n)` amortized | `O(log n)` | `O(log n)` khi có index | `O(n+m)` rebuild |
| Indexed binary heap | `O(1)` | `O(log n)` amortized | `O(log n)` | `O(log n)` theo ID | `O(n+m)` rebuild |
| D-ary heap | `O(1)` | `O(log_d n)` amortized | `O(d log_d n)` | `O(log_d n)` khi có index | `O(n+m)` rebuild |
| Binomial heap | `O(log n)` hoặc `O(1)` với min pointer | `O(log n)` worst-case | `O(log n)` | `O(log n)` | `O(log(n+m))` |
| Fibonacci heap | `O(1)` | `O(1)` amortized | `O(log n)` amortized | `O(1)` amortized | `O(1)` amortized |
| Pairing heap | `O(1)` | `O(1)` amortized | `O(log n)` amortized | Phụ thuộc biến thể/phân tích | `O(1)` amortized |

Các cận trong bảng mô tả số phép toán cấu trúc, không bao gồm chi phí của comparator tùy chỉnh, cấp phát, khóa đồng bộ hoặc truy cập dữ liệu ngoài bộ nhớ.

### 8.1. Bảng so sánh bộ nhớ và locality

| Cấu trúc | Biểu diễn thường gặp | Cấp phát | Cache locality | Độ phức tạp triển khai |
| --- | --- | --- | --- | --- |
| Binary heap | Mảng liên tục | Ít đối tượng; có thể resize | Tốt | Thấp |
| Indexed binary heap | Mảng + map vị trí | Mảng và map | Tốt ở mảng; map tùy loại | Trung bình |
| D-ary heap | Mảng liên tục | Ít đối tượng; có thể resize | Tốt | Thấp–trung bình |
| Binomial heap | Rừng cây có liên kết | Thường một nút mỗi phần tử | Thấp hơn mảng | Trung bình–cao |
| Fibonacci heap | Danh sách gốc và cây nhiều con | Nhiều nút/con trỏ/metadata | Thường thấp | Cao |
| Pairing heap | Cây nhiều nhánh bằng con trỏ | Thường một nút mỗi phần tử | Thường thấp | Trung bình |

Không nên so sánh chỉ bằng một cột Big-O. Trong hệ thống thực tế, chi phí cấp phát, số byte metadata, cache miss và chi phí quản lý handle có thể lấn át khác biệt về số phép so sánh.

## 9. Chi phí cấp phát và quyền sở hữu khi meld

Meld nhanh thường dựa vào việc **nối các cấu trúc hiện có**, không sao chép từng phần tử. Đổi lại, hệ thống phải quản lý quyền sở hữu bộ nhớ.

### 9.1. Mảng liên tục

Binary heap và d-ary heap thường dùng mảng động:

- Một vùng nhớ chứa các phần tử.
- Append có chi phí `O(1)` khấu hao.
- Khi hết dung lượng, cần cấp phát vùng mới và sao chép phần tử.
- Ghép hai heap tổng quát cần tạo vùng chứa `n+m` phần tử rồi heapify.

Nếu biết trước giới hạn phần tử, có thể reserve/cấp phát trước để tránh resize trong đoạn thời gian nhạy cảm. Cách này hữu ích cho hệ thống có latency quan trọng.

### 9.2. Nút cấp phát riêng lẻ

Binomial, Fibonacci và pairing heap thường dùng nút liên kết:

- Mỗi lần insert có thể tạo một node mới.
- Mỗi node mang thêm con trỏ và metadata.
- Meld có thể chỉ nối một vài liên kết, tránh di chuyển toàn bộ phần tử.
- Node rải rác trong heap có thể làm tăng cache miss và áp lực garbage collector.

Một **pool allocator** hoặc arena có thể giảm chi phí cấp phát riêng lẻ và tăng locality. Tuy nhiên, pool phải có vòng đời phù hợp: khi meld hai heap, vùng cấp phát của hai bên phải tương thích hoặc có cơ chế chuyển quyền sở hữu.

### 9.3. Hợp đồng meld cần rõ ràng

Trước khi dùng một API meld, hãy xác định:

1. Hai heap phải dùng comparator giống nhau hay chỉ cần tương thích về thứ tự?
2. Heap nguồn có bị làm rỗng sau khi meld không?
3. Handle cũ có tiếp tục trỏ đến đúng phần tử sau khi ghép không?
4. Có thể meld heap dùng allocator khác nhau không?
5. Ai chịu trách nhiệm giải phóng node sau khi ghép?
6. Có cho phép meld một heap với chính nó không?

Nếu API không định nghĩa các điều này, thao tác có thể tạo double-free, handle lỗi thời hoặc so sánh phần tử theo hai quy tắc khác nhau.

## 10. Decrease-key: dùng handle, index map hay lazy duplicates?

Có ba chiến lược thường gặp.

### 10.1. Handle hoặc index map

Giữ tham chiếu ổn định đến phần tử đang nằm trong heap. Khi khóa thay đổi:

- Tra vị trí trong `O(1)` (trung bình với map, hoặc truy cập trực tiếp bằng handle).
- Sift-up trong `O(log n)` với binary heap.
- Cập nhật handle/map sau mỗi swap.

Ưu điểm là chỉ giữ một bản ghi cho mỗi phần tử và kích thước hàng đợi thường gần số phần tử đang hoạt động.

### 10.2. Lazy duplicates

Nếu thư viện không hỗ trợ decrease-key, ta không sửa phần tử cũ. Khi tìm được khóa tốt hơn, thêm một bản ghi mới vào heap. Khi pop, bỏ qua bản ghi cũ nếu nó không còn khớp với trạng thái tốt nhất hiện tại.

Pseudocode:

```text
best[v] = infinity for every vertex v
best[source] = 0
push((0, source))

while heap not empty:
    (distance, u) = pop()

    if distance > best[u]:
        continue  # bản ghi cũ

    for each edge (u, v, weight):
        candidate = distance + weight
        if candidate < best[v]:
            best[v] = candidate
            push((candidate, v))
```

Ưu điểm:

- Dùng được với binary heap hoặc thư viện chỉ có `push`/`pop`.
- Không cần handle hay index map.
- Cài đặt đơn giản, dễ kiểm tra.

Đánh đổi:

- Có thể có nhiều bản ghi cho cùng một đỉnh.
- Heap có thể chứa `O(E)` bản ghi trong Dijkstra.
- Phải kiểm tra stale entry trước khi mở rộng đỉnh.

### 10.3. Chọn giữa hai chiến lược trong Dijkstra

Với đồ thị có trọng số không âm:

| Cách cài đặt | Thời gian thường dùng để phân tích | Bộ nhớ hàng đợi |
| --- | --- | --- |
| Indexed binary heap | `O((V+E) log V)` | `O(V)` |
| Binary heap + lazy duplicates | `O(V + E log(E+1))` | Có thể `O(E)` |
| Fibonacci heap với decrease-key | `O(E + V log V)` amortized | `O(V)` phần tử đang hoạt động |

Trong đồ thị đơn, `E` có thể lớn hơn `V`; vì vậy `log E` và `log V` cùng bậc trong nhiều trường hợp, nhưng số bản ghi và chi phí bộ nhớ vẫn khác nhau. Lazy duplicates thường dễ triển khai hơn; indexed heap kiểm soát số phần tử tốt hơn; Fibonacci heap có cận tiệm cận tốt nhưng phức tạp và có thể chậm hơn trong thực tế.

## 11. Chọn cấu trúc theo workload

Không có heap thắng ở mọi thao tác. Hãy đếm tỷ lệ thao tác thật của ứng dụng:

- `I`: số lần insert.
- `D`: số lần decrease-key.
- `X`: số lần extract-min.
- `M`: số lần meld.

Sau đó xem thao tác nào chiếm phần lớn chi phí và ràng buộc nào quan trọng nhất: độ trễ xấu nhất, throughput, bộ nhớ, locality hay chi phí cấp phát.

### 11.1. Ma trận lựa chọn

| Nhu cầu nổi bật | Cấu trúc nên thử đầu tiên | Lý do |
| --- | --- | --- |
| Chỉ insert và extract-min | Binary heap | Đơn giản, locality tốt, cận `O(log n)` |
| Decrease-key thường xuyên, muốn mảng liên tục | Indexed binary heap | Tra ID rồi sift-up trong `O(log n)` |
| Decrease-key nhiều hơn extract-min | D-ary heap | Giảm chiều cao, đổi lại extract-min quét nhiều con |
| Meld thường xuyên, cần cận worst-case logarithm | Binomial heap | Ghép rừng cây theo bậc trong `O(log n)` |
| Meld và decrease-key rất thường xuyên; ưu tiên cận amortized | Fibonacci heap | `O(1)` amortized cho meld và decrease-key |
| Muốn heap con trỏ có meld gọn, ưu tiên thực nghiệm | Pairing heap | Meld/insert rẻ, thường có hiệu năng thực tế tốt |
| Thư viện không có decrease-key | Binary heap + lazy duplicates | Không cần handle; bỏ qua bản ghi cũ |
| Latency ổn định, tránh cấp phát trong đường nóng | Binary/d-ary heap cấp phát trước | Mảng liên tục và kiểm soát dung lượng |

### 11.2. Ví dụ: lịch công việc trong một tiến trình

Một scheduler đơn giản liên tục thêm công việc và lấy công việc có deadline sớm nhất. Nếu không sửa deadline của phần tử đang nằm trong hàng đợi và không ghép hàng đợi con, binary heap thường phù hợp:

- `insert`: `O(log n)`.
- `peek`: `O(1)`.
- `extract-min`: `O(log n)`.
- Dữ liệu mảng dễ cấp phát trước và tận dụng cache.

Nếu deadline thay đổi thường xuyên, thêm ID và index map để hỗ trợ update. Nếu deadline chỉ thay đổi bằng cách tạo một phiên bản công việc mới, lazy duplicates có thể đơn giản hơn.

### 11.3. Ví dụ: ghép hàng đợi sự kiện

Giả sử mỗi worker mô phỏng một vùng của hệ thống và có một hàng đợi sự kiện riêng. Bộ điều phối thỉnh thoảng ghép hai hàng đợi để xử lý chung.

- Nếu ghép rất hiếm, binary heap + rebuild tuyến tính có thể đủ.
- Nếu ghép thường xuyên, binomial/pairing/Fibonacci heap đáng xem xét.
- Nếu dữ liệu nằm trong các arena riêng, phải tính cả chi phí chuyển ownership hoặc dùng allocator tương thích.

Một thao tác meld `O(1)` trên giấy không bảo đảm toàn bộ thao tác ghép hệ thống là `O(1)` nếu còn phải di chuyển dữ liệu phụ, map ID, khóa đồng bộ hoặc vùng cấp phát.

## 12. Đo hiệu năng trước khi đổi cấu trúc

Trước khi thay binary heap bằng một cấu trúc phức tạp, hãy benchmark đúng workload.

Nên đo:

- Tổng thời gian và throughput của chuỗi thao tác.
- Phân vị latency (p50, p95, p99), không chỉ thời gian trung bình.
- Số lần comparator được gọi.
- Số lần cấp phát/giải phóng node.
- Dung lượng đỉnh của heap và số phần tử stale.
- Cache miss nếu công cụ profiling hỗ trợ.
- Bộ nhớ thực tế trên mỗi phần tử, gồm cả con trỏ và map.

### 12.1. Tạo workload đại diện

Ít nhất nên có các kịch bản:

1. Nhiều insert rồi nhiều extract-min.
2. Insert xen kẽ extract-min.
3. Nhiều decrease-key trên phần tử ngẫu nhiên.
4. Decrease-key tập trung vào một nhóm nhỏ.
5. Meld các heap có kích thước tương đương.
6. Meld một heap lớn với nhiều heap nhỏ.
7. Khóa trùng nhau hoặc comparator có chi phí cao.

Không chỉ benchmark dữ liệu tăng dần. Thứ tự đầu vào ảnh hưởng số lần sift-up, hình dạng cây và hành vi cache.

### 12.2. Phân biệt throughput và latency

Một cấu trúc có amortized `O(1)` cho insert có thể thỉnh thoảng thực hiện một thao tác đắt do phải gom cây hoặc resize. Nếu hệ thống xử lý batch, throughput tổng có thể tốt. Nếu mỗi request có deadline latency nghiêm ngặt, một lần pause dài có thể không chấp nhận được.

Vì vậy, cận amortized rất hữu ích để phân tích tổng công việc, nhưng không thay thế phép đo latency của từng thao tác.

## 13. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chọn heap chỉ dựa trên một dòng Big-O | Bỏ qua allocation, cache và workload | Đếm tỷ lệ thao tác và benchmark |
| Gọi decrease-key mà không có handle/index | Phải tìm phần tử `O(n)` hoặc sửa nhầm phần tử | Dùng ID map, handle hoặc lazy duplicates |
| Quên cập nhật index map sau swap | Decrease-key trỏ sai vị trí | Cập nhật map ngay trong hàm swap |
| Ghép hai mảng heap bằng cách nối đuôi | Kết quả có thể vi phạm heap-order | Rebuild/heapify hoặc dùng heap có meld |
| Xem amortized `O(1)` là worst-case `O(1)` | Đánh giá thấp latency của thao tác đắt | Ghi rõ loại cận và đo p99 |
| Cho rằng Fibonacci heap luôn nhanh hơn binary heap | Bỏ qua con trỏ, cấp phát và cache miss | So sánh trên workload thực |
| Bỏ qua stale entries trong lazy duplicates | Xử lý lại trạng thái cũ, có thể lặp công việc | So sánh với best/current distance trước khi mở rộng |
| Meld hai heap dùng comparator khác nhau | Thứ tự ưu tiên của kết quả không nhất quán | Yêu cầu comparator tương thích |
| Meld nhưng không chuyển ownership | Có thể double-free hoặc rò rỉ node | Định nghĩa rõ heap nguồn bị tiêu thụ hay không |
| Tăng số nhánh `d` mà không đo extract-min | Mỗi mức phải quét nhiều con hơn | Đo cả decrease-key lẫn extract-min |
| Chỉ đo thời gian trung bình | Bỏ sót thao tác có latency đột biến | Đo p95/p99 và worst-case phù hợp |

## 14. Bài tập vận dụng

**Bài 1 — Decrease-key.** Vì sao binary heap dạng mảng cần biết chỉ số của phần tử trước khi thực hiện decrease-key? Nếu chỉ biết ID mà không có map, chi phí là bao nhiêu?

**Bài 2 — Meld.** Vì sao không thể nối trực tiếp hai mảng binary heap rồi coi mảng mới là heap hợp lệ? Cách tổng quát nào có thể dùng để ghép?

**Bài 3 — D-ary heap.** Khi tăng số con tối đa từ 2 lên `d`, chiều cao thay đổi thế nào? Vì sao extract-min phải so sánh nhiều phần tử con hơn?

**Bài 4 — Binomial heap.** Vì sao meld có thể thực hiện trong `O(log n)`? Mối liên hệ với phép cộng nhị phân là gì?

**Bài 5 — Fibonacci heap.** Phát biểu các cận amortized của insert, meld, decrease-key và extract-min. Vì sao không nên diễn giải `O(1)` amortized thành mọi lần gọi đều hằng số?

**Bài 6 — Pairing heap.** Vì sao cần thận trọng khi tuyên bố decrease-key của pairing heap là `O(1)` amortized?

**Bài 7 — Dijkstra.** Khi thư viện chỉ có push/pop, hãy mô tả lazy duplicates. Vì sao cần bỏ qua một entry khi pop nếu nó đã cũ?

**Bài 8 — Bộ nhớ.** So sánh locality và chi phí cấp phát giữa binary heap dạng mảng với Fibonacci heap dạng nút liên kết.

**Bài 9 — Chọn cấu trúc.** Một chương trình có rất nhiều decrease-key, ít extract-min, không cần meld và muốn giữ dữ liệu trong mảng. Bạn sẽ benchmark cấu trúc nào trước? Vì sao?

**Bài 10 — Hợp đồng meld.** Nêu bốn điều cần xác định về comparator, ownership, handle và allocator trước khi ghép hai heap.

<details>
<summary>Gợi ý đáp án</summary>

1. Sift-up cần bắt đầu từ vị trí hiện tại. Không có map/handle thì phải quét mảng tìm ID, tốn `O(n)`; sau đó sift-up `O(log n)`.
2. Mỗi heap chỉ đảm bảo quan hệ cha–con trong mảng riêng. Nối đuôi có thể đặt một khóa nhỏ vào vị trí con của cha lớn hơn. Có thể nối hai mảng rồi bottom-up heapify trong `O(n+m)`.
3. Chiều cao giảm từ khoảng `log2(n)` xuống `log_d(n)`. Khi sift-down, mỗi mức phải tìm con ưu tiên nhất trong tối đa `d` con, nên chi phí là `O(d log_d n)`.
4. Một heap có tối đa một cây mỗi bậc; khi ghép hai cây cùng bậc phải link và tạo carry sang bậc tiếp theo, giống cộng các bit nhị phân. Có `O(log n)` bậc.
5. Insert, meld, decrease-key là `O(1)` amortized; extract-min là `O(log n)` amortized; find-min là `O(1)` nếu giữ con trỏ. Một thao tác có thể thực hiện nhiều cắt hoặc hợp nhất, nhưng tổng chi phí chuỗi thao tác bị chặn bởi phân tích thế năng.
6. Cận decrease-key phụ thuộc biến thể và phân tích; pairing heap không nên được gán tự động bảo đảm `O(1)` amortized như Fibonacci heap.
7. Mỗi lần cải thiện distance, push một cặp `(distance, vertex)` mới. Khi pop, nếu distance không bằng giá trị tốt nhất hiện tại thì entry là stale và phải bỏ qua.
8. Binary heap dùng vùng nhớ liên tục, ít metadata và locality tốt. Fibonacci heap dùng nhiều con trỏ và node cấp phát riêng, hỗ trợ meld/decrease-key amortized tốt nhưng tốn metadata và có thể nhiều cache miss.
9. Thử indexed binary heap và d-ary heap với nhiều giá trị `d`; chúng hỗ trợ decrease-key bằng map/position và giữ biểu diễn mảng. So sánh theo tỷ lệ decrease-key/extract-min thực tế.
10. Comparator hai heap có tương thích không; heap nguồn có bị tiêu thụ không; handle cũ có còn hiệu lực không; allocator có tương thích và ai giải phóng node sau meld.

</details>

## 15. Ghi nhớ

**Hãy chọn heap theo những thao tác ứng dụng thực sự cần.** Binary heap dạng mảng là mặc định tốt cho insert/extract-min nhờ đơn giản, locality và chi phí cấp phát thấp. Indexed binary heap thêm map vị trí để decrease-key theo ID; d-ary heap giảm chiều cao khi decrease-key thường xuyên nhưng làm extract-min phải quét nhiều con.

Binomial heap hỗ trợ meld trong `O(log n)` worst-case. Fibonacci heap có insert, meld và decrease-key `O(1)` amortized, extract-min `O(log n)` amortized, nhưng dùng nhiều con trỏ và khó triển khai hơn. Pairing heap có meld/insert rẻ và thường đáng benchmark, song bảo đảm decrease-key phụ thuộc biến thể. Nếu thư viện không có decrease-key, lazy duplicates là một cách thực dụng, đổi lại hàng đợi có thể chứa nhiều bản ghi cũ.

Cuối cùng, Big-O chưa kể hết chi phí cấp phát, resize, cache locality, ownership và latency. Hãy đo tỷ lệ thao tác, bộ nhớ đỉnh và phân vị latency trên workload đại diện trước khi thay cấu trúc đang hoạt động tốt.
