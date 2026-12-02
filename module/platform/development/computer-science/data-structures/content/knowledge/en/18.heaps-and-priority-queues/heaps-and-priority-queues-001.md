# Kiểu dữ liệu trừu tượng hàng đợi ưu tiên và khóa ưu tiên

Một hệ thống xử lý công việc thường không muốn lấy yêu cầu đến trước nhất; nó muốn xử lý **yêu cầu quan trọng nhất hoặc cần được xử lý sớm nhất**. Bộ lập lịch CPU có thể ưu tiên tiến trình có mức ưu tiên cao, hệ thống định tuyến có thể chọn sự kiện có thời điểm gần nhất, còn thuật toán đường đi ngắn cần liên tục lấy đỉnh có khoảng cách tạm thời nhỏ nhất. Cấu trúc dữ liệu phù hợp cho các tình huống này là **hàng đợi ưu tiên (Priority Queue)**.

Điểm quan trọng là hàng đợi ưu tiên được định nghĩa bởi **hành vi trừu tượng**: thêm một phần tử kèm khóa ưu tiên, xem phần tử có ưu tiên cao nhất theo quy tắc đã chọn, rồi lấy phần tử đó ra. Nó không bắt buộc phải dùng heap. **Heap là một cách triển khai phổ biến** vì cân bằng tốt giữa chi phí thêm và lấy phần tử ưu tiên nhất.

Bài thuộc chương **Heap và hàng đợi ưu tiên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **Priority Queue ADT, khóa ưu tiên và hợp đồng thứ tự**, làm nền tảng để hiểu heap ở các bài tiếp theo.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **Priority Queue ADT** và phân biệt nó với queue FIFO, stack LIFO.
2. Giải thích vai trò của **priority key** và phân biệt khóa ưu tiên với payload/dữ liệu phần tử.
3. Phân biệt **min-priority queue** và **max-priority queue**.
4. Mô tả các thao tác `insert`, `peek`, `extract` và những thao tác mở rộng như `update_priority`, `remove` hoặc `meld`.
5. Xác định cách xử lý **các phần tử có cùng độ ưu tiên**, bao gồm chính sách ổn định FIFO.
6. Nêu các yêu cầu đối với comparator và giải thích vì sao khóa ưu tiên không nên thay đổi âm thầm khi phần tử đang nằm trong hàng đợi.
7. So sánh các cách triển khai bằng mảng/danh sách chưa sắp xếp, mảng/danh sách đã sắp xếp, heap và cây tìm kiếm cân bằng.
8. Chọn cấu trúc phù hợp dựa trên tỷ lệ thêm, xem đầu, lấy đầu, cập nhật khóa và yêu cầu bộ nhớ.
9. Nhận diện các ứng dụng như lập lịch, mô phỏng sự kiện, tìm đường và xử lý top-k.

## 2. Queue FIFO, stack LIFO và Priority Queue khác nhau thế nào?

Ba cấu trúc đều lưu một tập phần tử, nhưng chọn phần tử tiếp theo theo quy tắc khác nhau:

| Cấu trúc | Quy tắc lấy phần tử | Ví dụ |
|---|---|---|
| **Queue FIFO** | Phần tử vào trước ra trước | Khách đến quầy trước được phục vụ trước |
| **Stack LIFO** | Phần tử vào sau ra trước | Lệnh gọi hàm hoặc thao tác undo |
| **Priority Queue** | Phần tử có khóa ưu tiên đứng đầu theo comparator | Công việc khẩn cấp được xử lý trước |

Ví dụ có ba tác vụ được đưa vào theo thứ tự:

```text
Thời điểm thêm:       1          2          3
Tác vụ:              A          B          C
Ưu tiên:             5          1          3

Nếu số nhỏ hơn nghĩa là ưu tiên cao hơn:

Queue FIFO:          A → B → C
Stack LIFO:          C → B → A
Min-Priority Queue:  B → C → A
```

Priority Queue không quan tâm đơn thuần tác vụ nào đến trước. Nó quan tâm **khóa ưu tiên** của từng phần tử. Thứ tự giữa hai phần tử có cùng khóa phụ thuộc chính sách tie-breaking mà API quy định.

## 3. Priority Queue là một ADT

**Abstract Data Type (ADT)** mô tả dữ liệu và các thao tác mà người dùng được phép thực hiện, không quy định cách lưu trữ nội bộ.

Priority Queue thường được mô tả như một tập các entry:

```text
Entry = (priority_key, payload)

PriorityQueue:
    insert(priority_key, payload)
    peek()
    extract()
    is_empty()
    size()
```

Trong đó:

- `priority_key`: khóa dùng để so sánh thứ tự ưu tiên.
- `payload`: phần dữ liệu cần xử lý, có thể là tác vụ, đỉnh đồ thị, sự kiện, đối tượng hoặc bản ghi.

ADT bảo đảm rằng `peek` và `extract` trả về entry đứng đầu theo **quy tắc ưu tiên đã định nghĩa**. ADT không bắt buộc entry phải nằm trong một mảng, danh sách liên kết, heap hay cây.

### Hợp đồng cơ bản

Một hợp đồng tối thiểu có thể nói:

1. `insert(p, item)` thêm một entry mới vào hàng đợi.
2. `peek()` trả entry có ưu tiên cao nhất mà không xóa nó.
3. `extract()` trả và loại entry có ưu tiên cao nhất.
4. Nếu nhiều entry có cùng ưu tiên, thứ tự giữa chúng được xử lý theo chính sách tie-breaking.
5. `is_empty()` cho biết có entry nào hay không; `size()` trả số entry hiện tại.

Nếu hàng đợi rỗng, `peek`/`extract` có thể ném ngoại lệ, trả `None`/sentinel hoặc dùng kiểu kết quả `Optional`. Đây là quyết định của API; người dùng phải biết rõ hợp đồng.

## 4. Khóa ưu tiên và payload là hai khái niệm khác nhau

**Priority key** quyết định entry đứng trước hay sau. **Payload** là phần dữ liệu mà ứng dụng muốn lấy ra khi entry được chọn.

Ví dụ trong hệ thống hỗ trợ:

```text
priority_key = 1
payload = {
    ticket_id: "HD-204",
    customer: "Lan",
    issue: "Không đăng nhập được"
}
```

Nếu quy ước số nhỏ hơn là ưu tiên cao hơn, ticket có khóa `1` được xử lý trước. Nội dung khách hàng, mã ticket và mô tả sự cố không cần tham gia so sánh.

Một payload có thể là một cấu trúc phức tạp, không hỗ trợ phép so sánh. Điều đó không thành vấn đề nếu hàng đợi chỉ so sánh priority key. **Không nên vô tình so sánh payload khi hai khóa ưu tiên bằng nhau**, trừ khi API chủ ý quy định payload là tiêu chí phụ.

### Ví dụ khác

| Ứng dụng | Priority key | Payload |
|---|---|---|
| Lập lịch tác vụ | Mức khẩn cấp | Đối tượng task |
| Mô phỏng sự kiện | Thời điểm xảy ra | Sự kiện cần xử lý |
| Dijkstra | Khoảng cách tạm thời | Đỉnh đồ thị |
| Hệ thống ticket | Mức ưu tiên hỗ trợ | Nội dung ticket |
| Top-k | Điểm xếp hạng | Sản phẩm hoặc bản ghi |

Một priority key có thể là số, thời điểm, tuple nhiều thành phần hoặc một đối tượng có comparator. Nó không nhất thiết là một số nguyên đơn giản.

## 5. Min-Priority Queue và Max-Priority Queue

Có hai quy ước phổ biến:

- **Min-Priority Queue:** phần tử có khóa nhỏ nhất được lấy trước.
- **Max-Priority Queue:** phần tử có khóa lớn nhất được lấy trước.

Ví dụ:

```text
Các entry:
    (priority=8, payload=A)
    (priority=2, payload=B)
    (priority=5, payload=C)

Min-PQ:
    extract() → B (2)
    tiếp theo C (5), rồi A (8)

Max-PQ:
    extract() → A (8)
    tiếp theo C (5), rồi B (2)
```

Từ “ưu tiên cao” không tự động có nghĩa là số lớn hơn. Trong một ứng dụng, mức `1` có thể là khẩn cấp nhất; trong ứng dụng khác, điểm `100` có thể là tốt nhất. Vì vậy, hãy xác định **hướng so sánh** ngay trong hợp đồng.

### Định nghĩa bằng comparator

Ta có thể định nghĩa một hàm so sánh `higher(a, b)`:

- Min-PQ: `a` có ưu tiên cao hơn `b` nếu `a.priority < b.priority`.
- Max-PQ: `a` có ưu tiên cao hơn `b` nếu `a.priority > b.priority`.

Nếu dùng comparator tổng quát, thuật toán không nên giả định khóa là số. Nó chỉ cần biết cách xác định entry nào đứng trước.

## 6. Các thao tác cốt lõi

### 6.1. Insert / offer

Thêm một entry:

```text
insert(priority_key, payload)
```

Mỗi lần insert tạo một **entry mới**. Hai entry có thể mang cùng payload hoặc cùng priority key; nếu API cho phép, chúng vẫn là hai lần thêm riêng biệt.

### 6.2. Peek / find-min / find-max

Xem entry ưu tiên nhất mà **không loại bỏ** nó:

```text
entry = peek()
// Hàng đợi không thay đổi.
```

Trong min-PQ, thao tác thường được gọi là `find_min`; trong max-PQ, là `find_max`. `peek` là tên trung lập.

### 6.3. Extract / remove-top

Lấy và xóa entry ưu tiên nhất:

```text
entry = extract()
// Entry không còn nằm trong hàng đợi.
```

Sau extract, entry tiếp theo trở thành phần tử mà `peek` sẽ trả về.

### 6.4. Size và is_empty

- `size()` trả số entry hiện tại.
- `is_empty()` trả `true` khi không có entry.

Đây là các thao tác quản lý trạng thái, không quyết định thứ tự ưu tiên.

## 7. Các thao tác mở rộng

Không phải mọi Priority Queue đều hỗ trợ các thao tác sau. Chúng xuất hiện khi ứng dụng cần cập nhật hoặc quản lý entry đã được thêm.

| Thao tác | Ý nghĩa |
|---|---|
| `update_priority(handle, new_key)` | Thay khóa ưu tiên của một entry đã có |
| `decrease_key(handle, new_key)` | Giảm khóa trong min-PQ, thường làm entry ưu tiên hơn |
| `increase_key(handle, new_key)` | Tăng khóa trong min-PQ, thường làm entry kém ưu tiên hơn |
| `remove(handle)` | Xóa một entry cụ thể, không nhất thiết là entry đầu |
| `contains(handle)` | Kiểm tra entry còn nằm trong hàng đợi |
| `meld(other)` | Gộp hai hàng đợi ưu tiên thành một |

Tên `decrease_key`/`increase_key` mô tả thay đổi giá trị khóa, không phải tăng/giảm mức quan trọng theo cách nói thông thường. Với max-PQ, giảm số có thể làm phần tử **kém ưu tiên hơn**. Luôn diễn giải theo comparator.

### Handle là gì?

Nếu có nhiều entry trùng payload hoặc trùng priority key, chỉ truyền payload vào `update_priority` có thể không xác định được entry cần cập nhật. Một **handle** là định danh tham chiếu tới đúng entry đã insert.

Handle có thể là ID duy nhất do hàng đợi tạo, con trỏ/iterator tới node trong cấu trúc hỗ trợ, hoặc chỉ số trong một mảng vị trí nếu cấu trúc duy trì ánh xạ index.

Hợp đồng cần quy định handle có hợp lệ sau `extract`, `remove` hay `meld` không. Không nên dùng một handle đã hết hiệu lực.

## 8. Khóa ưu tiên có thể là tuple

Trong thực tế, một tiêu chí duy nhất thường không đủ. Có thể dùng tuple làm priority key:

```text
(deadline, -business_value, insertion_sequence)
```

Với thứ tự từ điển tăng dần, hệ thống sẽ:

1. Ưu tiên deadline sớm hơn.
2. Nếu cùng deadline, ưu tiên business value cao hơn vì giá trị được đảo dấu.
3. Nếu vẫn bằng nhau, entry được thêm sớm hơn đứng trước.

Ví dụ:

| Priority key | Payload | Vị trí trong min-PQ |
|---|---|---|
| `(10:00, -90, 4)` | Task A | Trước |
| `(10:00, -90, 7)` | Task B | Sau A |
| `(10:05, -100, 1)` | Task C | Sau các task 10:00 |

Tuple giúp biến nhiều tiêu chí thành một khóa duy nhất, nhưng phải chọn thứ tự các thành phần đúng với chính sách nghiệp vụ.

Không phải mọi tuple đều phù hợp: nếu một thành phần không thể so sánh với thành phần tương ứng của entry khác, comparator có thể thất bại. Payload không nên được đưa vào tuple chỉ để “cho đủ trường”.

## 9. Các phần tử có cùng ưu tiên

Priority Queue thường cho phép nhiều entry có **priority key bằng nhau**. Nhưng khi đó câu hỏi là: entry nào được lấy trước?

Có ba chính sách phổ biến:

1. **Không cam kết thứ tự:** bất kỳ entry nào trong nhóm cùng ưu tiên có thể được lấy trước.
2. **Ổn định FIFO (stable):** entry được insert trước được lấy trước trong nhóm cùng ưu tiên.
3. **Tie-break theo tiêu chí phụ:** ví dụ deadline, ID hoặc một thứ tự nghiệp vụ khác.

### Stable Priority Queue

Để đảm bảo FIFO trong nhóm cùng ưu tiên, có thể gắn một số thứ tự tăng dần `sequence`:

```text
effective_key = (priority_key, sequence)
```

Trong min-PQ, tuple được so sánh tăng dần:

- Priority key nhỏ hơn đứng trước.
- Nếu priority bằng nhau, sequence nhỏ hơn (được thêm sớm hơn) đứng trước.

Ví dụ:

```text
insert(2, A)  → (2, 0, A)
insert(1, B)  → (1, 1, B)
insert(2, C)  → (2, 2, C)

extract order: B, A, C
```

**Tính ổn định không tự có** chỉ vì cấu trúc tên là Priority Queue hoặc heap. Nếu ứng dụng cần FIFO khi bằng ưu tiên, phải đưa điều đó vào hợp đồng và triển khai tie-break rõ ràng.

### Khi cập nhật ưu tiên, sequence có thay đổi không?

Đây cũng là một quyết định API:

- **Giữ sequence gốc:** entry vẫn giữ vị trí đến trước trong nhóm ưu tiên mới.
- **Cấp sequence mới:** việc đổi ưu tiên được xem như tái gia nhập nhóm tại thời điểm cập nhật.

Hai cách cho kết quả khác nhau. Hãy chọn một cách và ghi rõ trong hợp đồng.

## 10. Comparator phải tạo ra một thứ tự nhất quán

Priority Queue phụ thuộc vào khả năng so sánh priority key. Comparator cần nhất quán, đặc biệt phải tránh các quan hệ mâu thuẫn.

Với thứ tự tăng dần thông thường:

- Nếu `a < b` và `b < c`, thì `a < c` (tính bắc cầu).
- Một khóa không nên vừa nhỏ hơn chính nó vừa không nhỏ hơn chính nó theo những cách gây mâu thuẫn.
- Nếu hai khóa được xem là tương đương, comparator phải xử lý chúng nhất quán với các khóa khác.

Một comparator không nhất quán có thể khiến heap hoặc cây không thể duy trì invariant thứ tự. Kết quả `peek`/`extract` lúc đó không còn đáng tin cậy.

### Ví dụ nguy hiểm: NaN

Với số thực IEEE 754, `NaN` không có thứ tự thông thường:

```python
nan = float("nan")
print(nan < 1.0)   # False
print(nan > 1.0)   # False
print(nan == 1.0)  # False
```

Nếu khóa ưu tiên có thể là NaN, cần quy định rõ vị trí của nó (đầu, cuối hoặc từ chối). Không nên để comparator mặc định xử lý mà không kiểm tra.

## 11. Không âm thầm thay đổi khóa khi entry đang ở trong hàng đợi

Giả sử min-PQ đang chứa:

```text
          2
        /   \
       5     7
```

Nếu phần tử mang khóa `7` bị sửa trực tiếp thành `1` mà không thông báo cho hàng đợi, cấu trúc nội bộ vẫn có thể nghĩ rằng `2` là phần tử nhỏ nhất. `peek` khi đó trả kết quả sai.

Nguyên tắc:

- Priority key nên bất biến trong thời gian entry nằm trong hàng đợi, hoặc
- Mọi thay đổi phải đi qua thao tác `update_priority`/`decrease_key`/`increase_key` để cấu trúc sửa lại vị trí.

Đây là **invariant thứ tự** của Priority Queue. Một khóa đổi mà không cập nhật cấu trúc có thể phá invariant dù không có phần tử nào được thêm hoặc xóa.

Nếu khóa được tính từ trạng thái bên ngoài (ví dụ mức pin, thời gian còn lại, điểm rủi ro), hãy lưu snapshot hoặc dùng cơ chế cập nhật có kiểm soát.

## 12. Priority Queue không tự quyết định chính sách ưu tiên

ADT chỉ sắp xếp theo khóa được cung cấp. Nó không tự biết tác vụ nào quan trọng trong thế giới thực.

Ví dụ hệ thống ticket:

- Priority key `1`: sự cố toàn hệ thống.
- Priority key `2`: người dùng không thể đăng nhập.
- Priority key `3`: yêu cầu thông tin thông thường.

Ứng dụng phải quyết định cách gán khóa. Nếu gán sai, Priority Queue vẫn hoạt động đúng theo comparator nhưng kết quả nghiệp vụ không đúng mong muốn.

### Starvation (bỏ đói)

Nếu tác vụ ưu tiên cao liên tục xuất hiện, tác vụ ưu tiên thấp có thể phải chờ rất lâu hoặc không bao giờ được xử lý. Đây là vấn đề của **chính sách lập lịch**, không phải lỗi sắp xếp của Priority Queue.

Các cách giảm starvation có thể gồm aging (tăng mức ưu tiên theo thời gian chờ), chia quota hoặc round-robin giữa các nhóm, dùng deadline/độ tuổi làm tiêu chí phụ, hoặc đặt giới hạn số tác vụ ưu tiên cao liên tiếp.

Nếu aging làm thay đổi priority key của các entry đang nằm trong hàng đợi, cần cập nhật cấu trúc hoặc thiết kế khóa sao cho thứ tự được tính lại một cách có kiểm soát.

## 13. Triển khai bằng mảng hoặc danh sách chưa sắp xếp

Ta có thể lưu entry theo thứ tự thêm, không duy trì thứ tự ưu tiên trong nội bộ.

| Thao tác | Độ phức tạp |
|---|---:|
| Insert | `O(1)` khấu hao nếu append |
| Peek | `O(n)` |
| Extract | `O(n)` để tìm cực trị, thêm `O(1)` để xóa nếu dùng swap với cuối |

Ưu điểm:

- Cài đặt đơn giản.
- Thêm entry nhanh.
- Hợp với workload thêm rất nhiều nhưng ít khi lấy phần tử ưu tiên nhất.

Nhược điểm:

- Mỗi lần peek/extract phải quét để tìm min/max.
- Không phù hợp khi cần liên tục lấy phần tử ưu tiên nhất.

Đây vẫn là một Priority Queue hợp lệ: ADT quan tâm kết quả quan sát được, không yêu cầu dữ liệu bên trong luôn được sắp xếp.

## 14. Triển khai bằng mảng hoặc danh sách đã sắp xếp

Nếu giữ các entry theo thứ tự ưu tiên, phần tử đầu hoặc cuối luôn là phần tử cần lấy.

| Thao tác | Độ phức tạp điển hình |
|---|---:|
| Insert | `O(n)` để tìm vị trí/chèn và dịch phần tử |
| Peek | `O(1)` |
| Extract | `O(1)` nếu lấy ở đầu/cuối phù hợp |

Ưu điểm:

- Peek và extract rất nhanh.
- Dễ quan sát trạng thái đã sắp xếp.

Nhược điểm:

- Insert phải dịch nhiều phần tử trong mảng động hoặc tìm/chèn vào danh sách.
- Nếu insert thường xuyên, chi phí có thể cao.

Một danh sách liên kết có thể chèn sau khi tìm vị trí, nhưng tìm vị trí vẫn `O(n)`; nếu đã có vị trí chèn thì liên kết mới có thể thêm `O(1)`.

## 15. Triển khai bằng binary heap

**Binary heap** là một cấu trúc thường dùng để triển khai Priority Queue. Với min-heap:

- Mỗi nút có tối đa hai con.
- Khóa của cha không lớn hơn khóa của các con.
- Root chứa phần tử có khóa nhỏ nhất.
- Cây có hình dạng **complete binary tree**: các tầng đầy từ trên xuống, tầng cuối điền từ trái sang phải.

Ví dụ:

```text
             2
           /   \
          5     7
         / \   /
        9   8  10

Mảng theo level-order:
    [2, 5, 7, 9, 8, 10]
```

Heap không giữ toàn bộ mảng được sắp xếp. Nó chỉ bảo đảm **khóa của cha đứng trước hoặc bằng khóa của con theo thứ tự heap**. Với min-heap, khóa cha không lớn hơn khóa con; với max-heap, khóa cha không nhỏ hơn khóa con. Vì vậy root là cực trị, còn những phần tử khác có thể nằm ở nhiều vị trí hợp lệ.

### Chi phí điển hình của binary heap

| Thao tác | Chi phí |
|---|---:|
| Peek | `O(1)` |
| Insert | `O(log n)` |
| Extract min/max | `O(log n)` |
| Build heap từ `n` entry | `O(n)` |
| Search tùy ý một payload | `O(n)` |
| Update priority có handle/index | `O(log n)` |

Binary heap cân bằng tốt insert và extract; vì vậy nó là lựa chọn mặc định phổ biến cho Priority Queue tổng quát.

## 16. Triển khai bằng cây tìm kiếm cân bằng

Một AVL tree hoặc Red–Black tree có thể lưu entry theo khóa tổng hợp `(priority, tie_breaker)`.

Khi đó:

- Tìm cực trị trái/phải: `O(log n)` trong cây cân bằng.
- Insert: `O(log n)`.
- Remove cực trị: `O(log n)`.
- Update priority: xóa entry cũ và chèn entry mới, thường `O(log n)`.
- Tìm/xóa entry cụ thể: `O(log n)` nếu có khóa định danh duy nhất.

Ưu điểm:

- Hỗ trợ thứ tự toàn phần, range query hoặc duyệt theo thứ tự.
- Có thể tìm phần tử kế tiếp/kề cận.
- Có thể hỗ trợ nhiều thao tác theo khóa mà binary heap không tối ưu.

Nhược điểm:

- Nhiều con trỏ và metadata hơn.
- Hằng số triển khai thường lớn hơn heap mảng.
- Nếu chỉ cần peek/extract cực trị, cây có thể phức tạp hơn mức cần thiết.

## 17. Bảng so sánh các cách triển khai

Giả sử `n` là số entry và bỏ qua chi phí so sánh khóa:

| Cách triển khai | Insert | Peek cực trị | Extract cực trị | Update key | Ghi chú |
|---|---:|---:|---:|---:|---|
| Mảng chưa sắp xếp | `O(1)` khấu hao | `O(n)` | `O(n)` | `O(n)` nếu phải tìm entry | Đơn giản, thêm nhanh |
| Mảng đã sắp xếp | `O(n)` | `O(1)` | `O(1)` | `O(n)` | Đọc đầu nhanh |
| Binary heap | `O(log n)` | `O(1)` | `O(log n)` | `O(log n)` nếu có handle | Cân bằng tốt |
| BST cân bằng | `O(log n)` | `O(log n)` hoặc `O(1)` nếu cache min/max | `O(log n)` | `O(log n)` | Hỗ trợ thứ tự đầy đủ |
| Bucket queue | Có thể `O(1)` hoặc phụ thuộc miền khóa | Phụ thuộc cách dò bucket | Phụ thuộc | Phụ thuộc | Hợp khóa nguyên trong miền nhỏ |

Không có một cấu trúc tốt nhất cho mọi workload. Nếu ứng dụng chỉ insert rồi extract nhiều, binary heap thường hợp lý. Nếu insert áp đảo, mảng chưa sắp xếp có thể đơn giản và nhanh. Nếu cần range query, cây cân bằng có thể đáng giá.

## 18. Ví dụ dùng Priority Queue trong Python

Python có module `heapq`, cung cấp các thao tác trên **min-heap**. Ví dụ sau dùng tuple `(priority, sequence, task)` để:

- Ưu tiên số nhỏ hơn.
- Giữ FIFO khi hai tác vụ có cùng priority.
- Không yêu cầu đối tượng task phải so sánh được với nhau, vì `sequence` là duy nhất.

```python
import heapq
import itertools


class StableMinPriorityQueue:
    def __init__(self):
        self._heap = []
        self._sequence = itertools.count()

    def insert(self, priority, payload):
        entry = (priority, next(self._sequence), payload)
        heapq.heappush(self._heap, entry)

    def peek(self):
        if not self._heap:
            raise IndexError("Priority Queue is empty")
        priority, sequence, payload = self._heap[0]
        return priority, payload

    def extract(self):
        if not self._heap:
            raise IndexError("Priority Queue is empty")
        priority, sequence, payload = heapq.heappop(self._heap)
        return priority, payload

    def is_empty(self):
        return not self._heap

    def size(self):
        return len(self._heap)


pq = StableMinPriorityQueue()
pq.insert(5, {"task": "A"})
pq.insert(1, {"task": "B"})
pq.insert(1, {"task": "C"})

print(pq.peek())     # (1, {"task": "B"})
print(pq.extract())  # (1, {"task": "B"})
print(pq.extract())  # (1, {"task": "C"})
print(pq.extract())  # (5, {"task": "A"})
```

### Vì sao tuple có sequence?

Nếu chỉ lưu `(priority, payload)`, khi hai priority bằng nhau, `heapq` sẽ thử so sánh payload. Nếu payload là dictionary hoặc object không hỗ trợ phép so sánh, chương trình có thể phát sinh `TypeError`. Thêm `sequence` duy nhất khiến so sánh dừng ở thành phần thứ hai, đồng thời tạo thứ tự FIFO cho các priority bằng nhau.

Ví dụ là một **min-PQ ổn định**. Nó không triển khai `update_priority` hoặc `remove(handle)`; nếu cần các thao tác đó, phải thêm ánh xạ handle và quy tắc xử lý entry cũ.

## 19. Cập nhật ưu tiên: decrease-key và lazy invalidation

Một số thuật toán cần thay đổi khóa của entry đang nằm trong Priority Queue. Ví dụ Dijkstra tìm được đường tốt hơn tới một đỉnh nên khoảng cách tạm thời của đỉnh giảm.

### Hướng A — Cập nhật trực tiếp với handle

Nếu cấu trúc lưu vị trí của mỗi entry, có thể:

1. Tìm entry qua handle trong `O(1)` (qua bảng ánh xạ).
2. Thay priority key.
3. Sift-up hoặc sift-down để khôi phục heap.

Trong binary heap có bảng `handle → index`, thao tác thường tốn `O(log n)`. Mỗi lần swap hai phần tử, bảng index phải được cập nhật.

### Hướng B — Lazy invalidation

Với một heap không hỗ trợ update trực tiếp, có thể:

1. Tạo một entry mới với priority mới.
2. Ghi nhận phiên bản mới nhất của handle.
3. Đánh dấu entry cũ là stale hoặc đã bị hủy.
4. Khi extract, bỏ qua entry stale cho tới khi gặp entry còn hiệu lực.

Ví dụ Dijkstra có thể đẩy một cặp `(distance, vertex)` mới mỗi lần tìm được đường ngắn hơn. Khi pop, nếu distance lấy ra không còn bằng distance tốt nhất hiện tại của vertex, bỏ qua nó.

Ưu điểm là code đơn giản, không cần giảm khóa tại chỗ. Nhược điểm là heap có thể chứa nhiều entry cũ, làm bộ nhớ và số lần pop tăng. Nếu cập nhật liên tục, cần cân nhắc compaction hoặc cấu trúc có handle.

## 20. Ứng dụng 1: lập lịch tác vụ

Một hệ thống có các tác vụ:

| Tác vụ | Priority | Ý nghĩa |
|---|---:|---|
| Khôi phục dịch vụ | 1 | Khẩn cấp |
| Gửi báo cáo | 4 | Bình thường |
| Dọn cache | 6 | Có thể trì hoãn |

Với min-PQ, hệ thống lấy tác vụ `1` trước, rồi `4`, rồi `6`.

Tuy nhiên, Priority Queue chỉ quyết định thứ tự theo khóa. Hệ thống còn phải quan tâm:

- Một tác vụ đang chạy có thể bị preempt hay không?
- Hai tác vụ cùng ưu tiên có FIFO không?
- Tác vụ ưu tiên thấp có thể bị starvation không?
- Khi deadline thay đổi, có cập nhật priority key không?
- Tác vụ đã hoàn tất có bị xóa khỏi hàng đợi hay không?

Đây là các quyết định của scheduler và hợp đồng ứng dụng.

## 21. Ứng dụng 2: mô phỏng sự kiện

Trong mô phỏng rời rạc theo thời gian, mỗi sự kiện có:

```text
priority_key = event_time
payload = event
```

Priority Queue lấy sự kiện có thời điểm nhỏ nhất trước:

1. Lấy sự kiện sớm nhất.
2. Cập nhật đồng hồ mô phỏng tới thời điểm sự kiện.
3. Xử lý sự kiện.
4. Sự kiện có thể tạo thêm các sự kiện tương lai và insert chúng.
5. Tiếp tục extract sự kiện sớm nhất.

Nếu nhiều sự kiện có cùng timestamp, hệ thống cần quy định tie-break: thứ tự tạo, loại sự kiện, hoặc một sequence ID. Không có tie-break, kết quả mô phỏng có thể khác nhau giữa các lần chạy nếu thứ tự cùng khóa không được bảo đảm.

## 22. Ứng dụng 3: Dijkstra và các thuật toán đồ thị

Trong Dijkstra, mỗi đỉnh có một khoảng cách tạm thời `dist[v]`. Ta cần liên tục chọn đỉnh chưa hoàn tất có `dist` nhỏ nhất:

```text
priority_key = dist[v]
payload = v
```

Min-PQ phù hợp vì `extract_min` chọn đỉnh có khoảng cách nhỏ nhất hiện tại. Khi tìm được đường tốt hơn tới một đỉnh, cần cập nhật priority hoặc thêm một entry mới và bỏ qua entry cũ khi lấy ra.

**Điều kiện quan trọng:** Dijkstra chuẩn yêu cầu trọng số cạnh không âm. Priority Queue không làm thuật toán đúng nếu giả định về trọng số bị vi phạm; nó chỉ cung cấp thao tác lấy khóa nhỏ nhất.

Một lựa chọn khác như A* dùng khóa `f(v)=g(v)+h(v)` để sắp xếp thứ tự mở rộng. Đây là ví dụ cho thấy priority key có thể là một giá trị được tính từ nhiều thành phần.

## 23. Khi nào không nên dùng Priority Queue?

Priority Queue không phải câu trả lời cho mọi yêu cầu thứ tự:

- Nếu cần lấy đúng phần tử thêm trước, dùng FIFO queue.
- Nếu cần lấy phần tử thêm sau, dùng stack.
- Nếu cần truy cập phần tử bất kỳ theo khóa, hash map hoặc cây tìm kiếm có thể phù hợp hơn.
- Nếu cần duyệt toàn bộ dữ liệu theo thứ tự nhiều lần, một cấu trúc đã sắp xếp có thể hiệu quả hơn.
- Nếu cần lấy k phần tử nhỏ nhất một lần, có thể dùng heap kích thước `k` hoặc sort tùy kích thước và workload.

Priority Queue phù hợp nhất khi ứng dụng **liên tục thêm entry và nhiều lần lấy entry cực trị theo một quy tắc ưu tiên**.

## 24. Những lỗi và ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Priority Queue luôn là heap” | ADT không quy định cấu trúc nội bộ | Heap chỉ là một implementation phổ biến |
| “Ưu tiên cao luôn là số lớn” | Hướng so sánh do ứng dụng chọn | Ghi rõ min-PQ hay max-PQ |
| “Priority key chính là payload” | Một cái quyết định thứ tự, một cái là dữ liệu cần xử lý | Tách priority và payload |
| “Các phần tử cùng priority luôn FIFO” | Stability không mặc định | Dùng sequence hoặc ghi rõ không cam kết |
| “Payload phải so sánh được” | Không cần nếu comparator chỉ so priority và tie-break | Không đưa payload vào khóa phụ vô tình |
| “Đổi priority trực tiếp trên object là đủ” | Cấu trúc có thể không biết để sắp xếp lại | Dùng update/decrease/increase key |
| “Extract chỉ xem đầu, không thay đổi cấu trúc” | Extract phải loại phần tử và duy trì invariant | Phân biệt peek và extract |
| “ADT bảo đảm mọi thao tác `O(log n)`” | Độ phức tạp phụ thuộc implementation | Nêu rõ cấu trúc được dùng |
| “Min-PQ tự ngăn starvation” | Nó chỉ lấy cực trị theo khóa hiện tại | Chính sách scheduler phải xử lý aging/fairness |
| “Comparator nào cũng được” | Thứ tự không nhất quán phá invariant | Comparator phải có quan hệ thứ tự hợp lệ |
| “Dijkstra dùng PQ thì luôn đúng” | Còn phụ thuộc trọng số cạnh không âm | Giữ đúng giả định thuật toán |

## 25. Bài tập vận dụng

**Bài 1 — Phân biệt ADT và implementation.** Vì sao có thể nói “binary heap triển khai Priority Queue” nhưng không nên nói “Priority Queue là binary heap”?

**Gợi ý:** ADT mô tả hành vi; heap là một cấu trúc cụ thể để thực hiện hành vi đó. Mảng chưa sắp xếp hoặc cây cân bằng cũng có thể triển khai Priority Queue.

**Bài 2 — Min hay max?** Một hệ thống gán số `1` cho sự cố khẩn cấp nhất và `5` cho việc ít khẩn cấp. Nên dùng min-PQ hay max-PQ?

**Gợi ý:** Min-PQ, vì khóa nhỏ nhất được lấy trước.

**Bài 3 — Priority và payload.** Với entry `(priority=2, payload={"task":"backup"})`, phần nào được comparator sử dụng?

**Gợi ý:** Priority key `2`; payload chỉ được trả về khi peek/extract.

**Bài 4 — Tie-breaking.** Ba entry cùng priority `4` được thêm theo thứ tự A, B, C. Muốn FIFO trong nhóm này cần bổ sung gì?

**Gợi ý:** Sequence tăng dần và so sánh `(priority, sequence)`.

**Bài 5 — Comparator.** Vì sao một comparator có thể cho `a<b`, `b<c` nhưng lại `a` không nhỏ hơn `c` gây vấn đề?

**Gợi ý:** Vi phạm tính bắc cầu; cấu trúc không thể duy trì thứ tự nhất quán.

**Bài 6 — Mảng chưa sắp xếp.** Nếu workload có một triệu insert nhưng chỉ một extract, implementation nào có thể đáng cân nhắc?

**Gợi ý:** Mảng chưa sắp xếp: insert khấu hao `O(1)`, chỉ trả chi phí quét `O(n)` một lần khi extract.

**Bài 7 — Mảng đã sắp xếp.** Nếu insert rất ít nhưng peek/extract cực trị diễn ra liên tục, mảng đã sắp xếp có lợi thế gì?

**Gợi ý:** Peek và extract ở đầu/cuối phù hợp có thể `O(1)`; đổi lại insert `O(n)`.

**Bài 8 — Binary heap.** Vì sao peek min-heap là `O(1)` nhưng extract-min là `O(log n)`?

**Gợi ý:** Root đã chứa min; extract phải đưa phần tử cuối lên root rồi sift-down để khôi phục heap.

**Bài 9 — Handle.** Nếu hai task có cùng payload và cùng priority, tại sao `update_priority(payload, p)` có thể mơ hồ?

**Gợi ý:** Không xác định được entry cụ thể; dùng handle/ID duy nhất.

**Bài 10 — Dijkstra.** Khi tìm được đường ngắn hơn tới một đỉnh, vì sao có thể cần decrease-key hoặc thêm entry mới?

**Gợi ý:** `dist[v]` đã đổi; vị trí của entry phải phản ánh khóa mới. Nếu không hỗ trợ decrease-key, dùng lazy duplicate và bỏ qua entry cũ.

**Bài 11 — Starvation.** Vì sao một tác vụ ưu tiên thấp có thể không bao giờ được lấy ra?

**Gợi ý:** Tác vụ ưu tiên cao liên tục được thêm; scheduler cần aging, quota hoặc fairness policy.

**Bài 12 — Chọn cấu trúc.** Một ứng dụng cần insert, peek-min và extract-min thường xuyên với số entry lớn. Vì sao binary heap là lựa chọn hợp lý?

**Gợi ý:** Insert và extract `O(log n)`, peek `O(1)`, triển khai mảng gọn và không phải giữ toàn bộ thứ tự như mảng đã sắp xếp.

## 26. Checklist thiết kế một Priority Queue

Trước khi chọn implementation, hãy xác định:

1. **Mục tiêu ưu tiên:** lấy khóa nhỏ nhất hay lớn nhất?
2. **Priority key:** kiểu dữ liệu nào và comparator ra sao?
3. **Payload:** có được tách biệt khỏi priority key không?
4. **Tie-breaking:** cùng ưu tiên thì tùy ý, FIFO hay theo tiêu chí phụ?
5. **Stability khi update:** đổi priority có giữ sequence cũ không?
6. **Operations:** chỉ insert/peek/extract hay còn update, remove, meld?
7. **Handles:** có cần định danh ổn định cho từng entry không?
8. **Mutable key:** làm thế nào để ngăn priority đổi âm thầm?
9. **Empty behavior:** peek/extract trên hàng đợi rỗng trả gì?
10. **Workload:** tỷ lệ insert, peek, extract, update và số entry lớn nhất?
11. **Implementation:** mảng chưa sắp xếp, mảng đã sắp xếp, heap, cây cân bằng hay bucket?
12. **Fairness:** có nguy cơ starvation và có cần aging/quota không?
13. **Complexity:** đang nói độ phức tạp của ADT hay của một implementation cụ thể?

## 27. Tổng kết

**Priority Queue là một ADT lưu các entry gồm khóa ưu tiên và payload, hỗ trợ thêm entry, xem phần tử ưu tiên nhất và lấy phần tử đó ra.** Min-PQ lấy khóa nhỏ nhất; max-PQ lấy khóa lớn nhất. Hướng so sánh, cách xử lý khóa bằng nhau, tính ổn định và hành vi khi hàng đợi rỗng đều phải được quy định rõ.

**Priority key không đồng nghĩa với payload**: khóa quyết định thứ tự, payload là dữ liệu ứng dụng cần nhận lại. Comparator phải nhất quán, và khóa của entry không được thay đổi âm thầm khi nó đang nằm trong hàng đợi. Nếu cần cập nhật, dùng thao tác có kiểm soát và handle phù hợp.

ADT không bắt buộc dùng heap. Mảng chưa sắp xếp có insert nhanh; mảng đã sắp xếp có peek/extract nhanh; binary heap cân bằng insert `O(log n)`, peek `O(1)` và extract `O(log n)`; cây tìm kiếm cân bằng hỗ trợ thêm các truy vấn theo thứ tự. **Chọn implementation theo workload và hợp đồng thực tế**, đồng thời nhớ rằng chính sách ưu tiên và fairness thuộc về ứng dụng, còn Priority Queue chỉ thực thi thứ tự đã được định nghĩa.
