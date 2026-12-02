# Đo kích thước dữ liệu và xác định phép toán cơ bản

Trong phân tích cấu trúc dữ liệu, câu hỏi "dữ liệu lớn đến đâu?" phải được trả lời **trước** câu hỏi "thuật toán nhanh đến đâu?". Sau đó, ta cần xác định chính xác những phép toán hệ thống thực hiện: truy cập phần tử, tìm theo khóa, thêm, xóa, duyệt, lấy phần tử ưu tiên hoặc khám phá quan hệ giữa các nút.

Kích thước dữ liệu và tập phép toán là hai đầu vào của một **đặc tả chi phí**. Chúng giúp so sánh mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên thời gian, bộ nhớ và những bất biến phải duy trì. Chỉ nói "có nhiều dữ liệu" hoặc "cần tìm kiếm nhanh" chưa đủ để chọn cấu trúc phù hợp.

Sau bài này, bạn có thể:

1. Chọn biến kích thước có ý nghĩa (`n`, `m`, `V`, `E`, độ dài khóa, số truy vấn), kể cả khi bài toán có nhiều chiều dữ liệu.
2. Phân biệt kích thước logic, số byte lưu trữ và bộ nhớ phát sinh khi thao tác.
3. Viết đặc tả đầu vào, kết quả, tiền điều kiện, hậu điều kiện và bất biến của một phép toán.
4. Đếm thao tác cơ bản để nhận diện trường hợp tốt, xấu, khấu hao và đánh đổi theo tần suất sử dụng.
5. Sử dụng các phép đo thực nghiệm một cách đúng ngữ cảnh, không nhầm số đo máy cụ thể với độ phức tạp tiệm cận.

## 1. Kích thước dữ liệu là gì?

**Kích thước đầu vào** là đại lượng mô tả quy mô phần dữ liệu mà thao tác phải xử lý. Nó có thể là số phần tử trong mảng, số nút và cạnh của đồ thị, tổng độ dài chuỗi hoặc số mục được lưu trong bảng băm. Ký hiệu phù hợp phụ thuộc vào **đại lượng nào thực sự làm thay đổi lượng công việc**.

| Bài toán / cấu trúc | Đại lượng cần đo | Vì sao quan trọng? |
| --- | --- | --- |
| Mảng hoặc danh sách liên kết | `n`: số phần tử | Duyệt tuần tự có thể phải xét cả `n` phần tử. |
| Stack hoặc queue | `n`: số phần tử đang chứa | Lấy một phần tử ở đúng đầu thường không cần duyệt hết `n`, nhưng bộ nhớ tăng cùng `n`. |
| Bảng băm | `n`: số khóa; `b`: số ô/bucket; `L`: độ dài khóa | Hiệu năng phụ thuộc vào tải `n/b`, va chạm và chi phí băm/so sánh khóa. |
| Cây | `n`: số nút; `h`: chiều cao | Tìm hoặc đi từ gốc xuống lá thường theo đường dài tối đa `h`. |
| Heap nhị phân | `n`: số phần tử | Chiều cao heap là `O(log n)`; thêm/lấy gốc có thể phải điều chỉnh theo đường này. |
| Đồ thị | `V`: số đỉnh; `E`: số cạnh | Duyệt toàn bộ đỉnh và cạnh thường có chi phí `O(V + E)` nếu dùng danh sách kề. |
| Chuỗi văn bản | `c`: số điểm mã Unicode; `B`: số byte mã hóa | Thao tác theo ký tự và thao tác trên byte có thể xử lý những kích thước khác nhau. |
| Xử lý nhiều truy vấn | `n`: dữ liệu đang lưu; `q`: số truy vấn | Xây chỉ mục một lần rồi trả lời `q` truy vấn khác với chỉ trả lời một truy vấn. |

Trong đồ thị, `V` và `E` cần tách riêng: hai đồ thị đều có `1.000` đỉnh nhưng một đồ thị chỉ có `999` cạnh, đồ thị kia có hàng trăm nghìn cạnh. Chi phí duyệt và bộ nhớ của chúng khác đáng kể.

Tương tự, với bài toán ghép hai tập `A`, `B`, cần ký hiệu `n = |A|` và `m = |B|`; viết `O(n²)` khi thực tế là `O(nm)` sẽ che mất trường hợp hai tập có kích thước rất khác nhau.

### Kích thước logic khác dung lượng bộ nhớ

Kích thước logic là **số đối tượng hoặc quan hệ**; dung lượng vật lý là **số byte được sử dụng để biểu diễn chúng**. Ví dụ, một triệu số nguyên 64-bit lưu liên tiếp cần khoảng `8.000.000` byte (*8 MB* theo hệ thập phân) chỉ tính phần giá trị. Trong cấu trúc gồm các đối tượng, con trỏ, thông tin quản lý bộ nhớ và phần dung lượng dự phòng, lượng RAM sử dụng có thể lớn hơn đáng kể.

Ta cũng cần phân biệt:

- **Bộ nhớ dữ liệu đầu vào:** nơi lưu các phần tử mà bài toán đã có.
- **Bộ nhớ phụ (auxiliary space):** vùng nhớ cấp thêm khi thao tác, ví dụ tập `visited` cho BFS hoặc mảng tạm khi sắp xếp.
- **Bộ nhớ đỉnh (peak memory):** tổng bộ nhớ đang giữ tại thời điểm cao nhất, có thể gồm cả dữ liệu đầu vào, dữ liệu đầu ra và phần bổ sung.
- **Dung lượng trên đĩa hoặc sau mã hóa:** số byte của tệp/luồng dữ liệu, không tự động bằng RAM khi tải và giải mã.

Khi báo cáo "thuật toán cần `O(1)` bộ nhớ phụ", điều đó **không có nghĩa** toàn hệ thống chỉ cần `O(1)` byte; dữ liệu đang lưu vẫn có thể chiếm `O(n)`.

### Một ví dụ với văn bản Unicode

Trong Python, `len(s)` đếm số điểm mã Unicode trong chuỗi; số byte sau khi mã hóa UTF-8 có thể khác, và số ký tự người đọc thấy cũng có thể khác nếu có các dấu kết hợp.

```python
text = "Cấu trúc dữ liệu"

code_points = len(text)
utf8_bytes = len(text.encode("utf-8"))

print("Số điểm mã:", code_points)
print("Số byte UTF-8:", utf8_bytes)
```

Vì vậy, khi so sánh hoặc băm khóa là chuỗi, cần biết đang giả định khóa có độ dài cố định hay tính cả chi phí xử lý khóa. Bản thân `len(text.encode("utf-8"))` phải duyệt và tạo dữ liệu mã hóa; đó không phải một phép đo byte miễn phí về thời gian và bộ nhớ.

## 2. Chọn biến kích thước theo đúng phép toán

Không có một ký hiệu `n` cố định cho mọi thuật toán. **Hãy đặt biến theo dữ liệu mà phép toán thực sự truy cập**, rồi nêu rõ định nghĩa trước khi dùng ký hiệu Big-O.

Ví dụ hệ thống quản lý công việc có:

- `n = 50.000` công việc được lưu theo mã ID.
- `E = 120.000` cạnh phụ thuộc giữa công việc; coi mỗi công việc là một đỉnh nên `V = n`.
- `q = 10.000` lần tra công việc theo ID trong một phiên.
- `k`: độ dài một ID cần băm hoặc so sánh.

Với từng phép toán, tham số phù hợp có thể thay đổi:

| Phép toán | Kích thước liên quan | Không nên nhầm với |
| --- | --- | --- |
| Tìm theo ID trong mảng chưa sắp xếp | `n` | `E`: số quan hệ không ảnh hưởng đến quét mảng ID. |
| Tìm trong bảng băm | `n`, dung lượng bảng, độ dài khóa `k` | Chỉ nói `O(1)` mà không nêu giả định băm/so sánh khóa. |
| Duyệt công việc phụ thuộc bằng BFS | `V`, `E` | Chỉ tính `V` rồi bỏ qua số cạnh. |
| Xử lý toàn bộ truy vấn bằng tìm tuyến tính | `q`, `n` | Chỉ tính chi phí của một truy vấn. |
| Duyệt một nhánh cây | `h` hoặc số nút thực sự duyệt | Luôn coi mọi thao tác trên cây là `O(n)`. |

Chi phí cho `q` lần tìm tuyến tính có thể là `O(qn)` trong trường hợp xấu. Nếu thay bằng một chỉ mục tra cứu, cần cộng **chi phí xây dựng chỉ mục** và **chi phí của từng truy vấn** trước khi kết luận cách nào phù hợp.

### Thu thập số đo dữ liệu thực tế

Với biểu diễn danh sách kề của đồ thị có hướng, số đỉnh và cạnh có thể được tính như sau:

```python
outgoing = {
    "T1": ["T2", "T3"],
    "T2": ["T4"],
    "T3": ["T4"],
    "T4": [],
}

V = len(outgoing)                        # 4 đỉnh
E = sum(len(neighbors) for neighbors in outgoing.values())  # 4 cạnh

print(f"V={V}, E={E}")
```

Đoạn mã giả định **mỗi đỉnh có đúng một khóa** trong `outgoing`, mọi đầu mút cạnh đều nằm trong tập khóa và mỗi phần tử của danh sách hàng xóm đại diện một cạnh. Đối với đồ thị vô hướng lưu mỗi cạnh ở cả hai đầu, tổng độ dài danh sách kề bằng `2E` nếu không có quy ước đặc biệt khác; không được lấy trực tiếp làm số cạnh vô hướng.

`len(outgoing)` là phép lấy kích thước từ đối tượng `dict`, thông thường `O(1)` trong Python. Phép `sum(...)` phải duyệt qua các danh sách gắn với từng đỉnh để lấy độ dài, nên đoạn tính `E` thực hiện `O(V)` lần đọc độ dài danh sách (với cách lưu list của Python). Giá trị đo và **chi phí để đo** là hai khái niệm khác nhau.

## 3. Xác định những phép toán cơ bản

**Phép toán** là hành động mà người dùng hoặc thuật toán yêu cầu cấu trúc dữ liệu thực hiện. Một *đặc tả logic* mô tả đầu vào và kết quả; một *cài đặt* cụ thể mới xác định cách làm và chi phí.

| Nhóm | Phép toán tiêu biểu | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Truy cập | `get(i)` | `i` có hợp lệ không? Có cần truy cập ngẫu nhiên? |
| Tìm kiếm | `find(value)`, `get_by_key(key)` | Trả phần tử đầu tiên, tất cả kết quả hay báo không tồn tại? |
| Thêm | `append(value)`, `insert(i, value)` | Thêm ở vị trí nào? Nếu trùng khóa thì sao? |
| Xóa | `remove(value)`, `delete(key)` | Xóa một hay mọi giá trị trùng? Xóa phần tử vắng mặt thế nào? |
| Cập nhật | `set(i, value)`, `update_priority(id, p)` | Cập nhật có làm hỏng thứ tự hoặc chỉ mục không? |
| Duyệt | `iterate()`, `filter(predicate)` | Cần mọi phần tử, theo thứ tự nào? |
| Stack | `push(x)`, `pop()`, `peek()` | Có bảo đảm vào sau ra trước (LIFO)? |
| Queue | `enqueue(x)`, `dequeue()`, `front()` | Có bảo đảm vào trước ra trước (FIFO)? |
| Ưu tiên | `find_min()`, `extract_min()`, `decrease_key()` | Cực trị theo tiêu chí nào? Có cần sửa mức ưu tiên? |
| Cây / đồ thị | `children(node)`, `neighbors(v)`, `reachable(u, v)` | Quan hệ có hướng không? Có chu trình? |

Không nên chỉ ghi "tìm nhanh". Với một thao tác, hãy xác định ít nhất:

1. **Đầu vào:** gồm những tham số nào, kiểu và miền giá trị ra sao?
2. **Đầu ra:** trả giá trị, vị trí, boolean, tập kết quả hay ngoại lệ?
3. **Tiền điều kiện:** điều gì phải đúng trước khi gọi?
4. **Hậu điều kiện:** điều gì phải đúng sau khi thao tác thành công?
5. **Bất biến:** điều gì bắt buộc được giữ đúng qua mọi lần cập nhật?
6. **Tần suất và ràng buộc:** thao tác xảy ra bao nhiêu lần, ngân sách thời gian và RAM là gì?

### Ví dụ đặc tả: `insert_unique(id, task)`

Giả sử `tasks_by_id` là một bảng băm lưu công việc bằng ID:

| Thành phần | Đặc tả |
| --- | --- |
| Đầu vào | `id`: chuỗi không rỗng; `task`: bản ghi công việc. |
| Tiền điều kiện | Bảng ở trạng thái hợp lệ, `id` hợp lệ theo quy tắc ứng dụng. |
| Kết quả thành công | Thêm một công việc và trả xác nhận. |
| Trường hợp thất bại | Nếu `id` đã tồn tại, báo trùng khóa và không thay đổi bảng. |
| Hậu điều kiện | `tasks_by_id[id]` tham chiếu đúng công việc mới; số mục tăng đúng một khi thêm thành công. |
| Bất biến | Mỗi ID ánh xạ đến tối đa một công việc; bản ghi có thể tìm lại bằng ID. |

Với bảng băm chất lượng và hệ số tải được duy trì hợp lý, thao tác tìm/kiểm tra trùng và thêm thường có **chi phí kỳ vọng `O(1)` theo số phần tử** khi xem thao tác băm/so sánh khóa là hằng số. Nếu độ dài khóa không bị chặn, cần tính thêm thời gian xử lý khóa; va chạm xấu cũng có thể làm chi phí tăng.

## 4. Đếm thao tác cơ bản để ước lượng thời gian

Phân tích độ phức tạp bắt đầu bằng việc chọn **đơn vị thao tác**: so sánh hai khóa, đọc một phần tử, gán một tham chiếu, kiểm tra một cạnh hoặc hoán đổi hai giá trị. Sau đó đếm số lần thao tác ấy xảy ra theo kích thước đầu vào.

Ví dụ tìm lần xuất hiện đầu tiên của `target` trong một mảng chưa sắp xếp:

```python
def find_first(values, target):
    comparisons = 0

    for index, value in enumerate(values):
        comparisons += 1
        if value == target:
            return index, comparisons

    return -1, comparisons


print(find_first([7, 4, 9, 2, 5], 7))   # (0, 1)
print(find_first([7, 4, 9, 2, 5], 2))   # (3, 4)
print(find_first([7, 4, 9, 2, 5], 8))   # (-1, 5)
print(find_first([], 8))                # (-1, 0)
```

Đặt `n = len(values)`, coi mỗi phép so sánh hai giá trị là `O(1)`:

| Tình huống | Số phép so sánh `==` | Kết luận |
| --- | --- | --- |
| Phần tử đầu tiên khớp, `n > 0` | `1` | Trường hợp tốt nhất `Θ(1)`. |
| Phần tử ở vị trí `i` (đánh chỉ số từ 0) | `i + 1` | Phụ thuộc vị trí phần tử. |
| Không có phần tử khớp | `n` | Trường hợp xấu nhất `Θ(n)`. |
| Phần tử xuất hiện đúng một lần, vị trí đều nhau và chắc chắn tìm thấy | Trung bình `(n + 1)/2` | Trung bình `Θ(n)` theo giả định phân phối đã nêu. |

Đếm phép so sánh không bao gồm mọi chi phí điều khiển vòng lặp, nhưng đủ để nhận diện xu hướng. Khi giá trị là chuỗi dài hoặc đối tượng so sánh phức tạp, một phép `==` **có thể không còn `O(1)`**; khi ấy cần bổ sung biến mô tả kích thước giá trị.

### Từ số phép toán tới Big-O, Big-Theta

- `O(f(n))` là **cận trên tiệm cận**: chi phí không tăng nhanh hơn một bội hằng của `f(n)` từ một ngưỡng đủ lớn.
- `Ω(f(n))` là **cận dưới tiệm cận**.
- `Θ(f(n))` là **cận chặt tiệm cận**, khi cả cận trên và cận dưới cùng bậc.

Ví dụ, nếu một phép duyệt thực hiện `3n + 5` thao tác cơ bản, thì tổng số thao tác là `Θ(n)`. Không nên kết luận hai chương trình đều `O(n)` thì chắc chắn chạy nhanh ngang nhau: hệ số hằng, kiểu dữ liệu, bố cục bộ nhớ, ngôn ngữ và phần cứng vẫn ảnh hưởng đến thời gian thực.

### Trường hợp xấu, trung bình và khấu hao khác nhau

**Trường hợp xấu** xét đầu vào gây nhiều công việc nhất ở một kích thước xác định. **Trung bình** cần một giả định phân phối đầu vào hoặc truy vấn; không có phân phối thì câu "trung bình `O(1)`" không có cơ sở rõ ràng. **Khấu hao (amortized)** chia tổng chi phí của một *chuỗi thao tác* cho số thao tác, không đòi hỏi phân phối xác suất.

Ví dụ, mảng động thêm phần tử vào cuối thường mất `O(1)`, nhưng lần tăng dung lượng có thể phải sao chép `n` phần tử nên mất `O(n)` cho lần đó. Nếu chính sách tăng dung lượng theo tỉ lệ cố định lớn hơn 1, chi phí **khấu hao mỗi lần thêm cuối** là `O(1)` qua một chuỗi thêm dài.

## 5. Cùng một phép toán, chi phí khác nhau theo cấu trúc

Bảng dưới đây dùng `n` là số phần tử, `h` là chiều cao cây, `V`/`E` là số đỉnh/cạnh. Đây là những chi phí thường gặp **theo giả định cài đặt đã nêu**, không phải lời hứa về thời gian cho mọi phiên bản.

| Cấu trúc | Phép toán cơ bản | Chi phí tiêu biểu | Điều kiện / ghi chú |
| --- | --- | --- | --- |
| Mảng động | Truy cập theo chỉ số | `O(1)` | Vị trí hợp lệ, có thể tính địa chỉ trực tiếp. |
| Mảng động | Chèn vào giữa / xóa ở giữa | `O(n)` | Phải dịch các phần tử phía sau. |
| Mảng động | Thêm cuối | `O(1)` khấu hao | Một lần cấp phát lại có thể `O(n)`. |
| Danh sách liên kết | Chèn/xóa tại nút đã biết | `O(1)` | Có các tham chiếu cần thiết; tìm vị trí trước đó có thể `O(n)`. |
| Danh sách liên kết | Truy cập phần tử thứ `i` | `O(n)` trong trường hợp xấu | Phải lần theo các nút. |
| Stack | `push`, `pop`, `peek` | `O(1)` thường gặp | Đúng cách cài đặt (mảng động: khấu hao cho `push`). |
| Queue | `enqueue`, `dequeue` | `O(1)` thường gặp | Dùng deque/danh sách liên kết phù hợp; xóa đầu mảng động có thể `O(n)`. |
| Bảng băm | Tìm, chèn, xóa khóa | Kỳ vọng `O(1)` | Giả định băm và so sánh khóa có chi phí hằng số, kiểm soát tải/va chạm. |
| Cây tìm kiếm nhị phân | Tìm, chèn, xóa | `O(h)` | Nếu cân bằng: `h = O(log n)`; nếu suy biến: `h = O(n)`. |
| Heap nhị phân | Xem gốc | `O(1)` | Chỉ phần tử cực trị ở gốc, không có thứ tự toàn cục. |
| Heap nhị phân | Chèn, lấy gốc | `O(log n)` | Điều chỉnh theo chiều cao heap. |
| Đồ thị với danh sách kề | Duyệt BFS/DFS từ một đỉnh | `O(V + E)` cận trên | Số thực tế tỷ lệ đỉnh/cạnh **có thể tới được**. |
| Đồ thị với ma trận kề | Kiểm tra một cạnh `(u, v)` | `O(1)` | Ma trận cần `O(V²)` bộ nhớ. |

Ví dụ: cùng là **xóa một phần tử**, nhưng "xóa tại chỉ số `i`" trên mảng, "xóa nút đã có con trỏ" trong danh sách liên kết và "xóa theo khóa" trong bảng băm là ba hợp đồng thao tác khác nhau. Muốn so sánh công bằng, cần đồng nhất **đầu vào được cung cấp** và **kết quả phải đạt được**. Nếu một phương án đã được đưa sẵn vị trí còn phương án khác phải tự tìm, phép so sánh sẽ lệch.

### Phân tích bộ nhớ và thời gian của đồ thị

Một đồ thị đơn có hướng với `V` đỉnh có tối đa `V(V - 1)` cạnh nếu không cho phép cạnh tự khép. Vì vậy, `E` có thể tăng tới bậc `V²`:

- **Danh sách kề:** lưu các danh sách đỉnh kề, bộ nhớ `O(V + E)`; BFS/DFS cần `O(V + E)` thời gian trong trường hợp duyệt toàn đồ thị.
- **Ma trận kề:** lưu bảng `V × V`, bộ nhớ `O(V²)`; kiểm tra một cạnh ở ô `[u][v]` mất `O(1)`, nhưng liệt kê hàng xóm một đỉnh thường phải quét `V` ô.

Với `V = 10.000`, ma trận có `100.000.000` ô. Nếu biểu diễn cực gọn dùng đúng một byte mỗi ô thì riêng các ô đã cần khoảng `100 MB`; kiểu ma trận và môi trường chạy thực tế có thể cần nhiều hơn hoặc nén bit thành ít hơn. Không suy ra số byte thực của chương trình chỉ từ Big-O.

## 6. Tính đến tần suất phép toán và chi phí xây dựng chỉ mục

Để chọn cấu trúc dữ liệu, hãy ước lượng một **khối lượng công việc (workload)**: số lần đọc, thêm, xóa, duyệt, cập nhật và loại truy vấn chiếm nhiều tài nguyên nhất.

Giả sử có `n` bản ghi và `q` truy vấn tìm theo ID, với khóa có chi phí xử lý được coi là hằng số:

| Phương án | Chuẩn bị dữ liệu | Một lần tìm | Tổng chi phí cho `q` lần tìm |
| --- | --- | --- | --- |
| Quét mảng chưa sắp xếp | Không cần xây chỉ mục riêng | `O(n)` trường hợp xấu | `O(qn)` |
| Sắp mảng rồi tìm nhị phân | `O(n log n)` để sắp | `O(log n)` | `O(n log n + q log n)` |
| Xây bảng băm theo ID | Kỳ vọng `O(n)` | Kỳ vọng `O(1)` | Kỳ vọng `O(n + q)` |

Các tổng trên giả định **dữ liệu không thay đổi trong lúc trả lời các truy vấn**. Khi có nhiều thao tác thêm/xóa, phải cộng chi phí cập nhật mảng sắp xếp hoặc chỉ mục, tính cả bộ nhớ phụ và yêu cầu giữ bất biến. Nếu dữ liệu rất nhỏ, cách quét mảng vẫn có thể đơn giản và nhanh trong thực tế dù Big-O lớn hơn.

Một đặc tả workload dễ đọc có thể là:

```text
Dữ liệu lưu:             n = 50.000 công việc
Tra cứu theo ID:         10.000 lần/phiên
Thêm hoặc xóa:          100 lần/phiên
Duyệt tất cả công việc:  10 lần/phiên
Truy vấn quan hệ:        200 lần/phiên
Yêu cầu đúng đắn:        ID duy nhất; đồ thị phụ thuộc không có chu trình
Giới hạn:               ngân sách bộ nhớ, thời gian đáp ứng phải đo thực tế
```

Từ đây có thể ưu tiên bảng băm cho tra cứu ID, danh sách kề cho phụ thuộc, heap cho công việc ưu tiên nhất và mảng khi cần duyệt liên tiếp. Dùng nhiều cấu trúc đồng thời kéo theo việc **đồng bộ khi cập nhật**; chỉ mục sai có thể tạo kết quả sai ngay cả khi từng cấu trúc riêng lẻ vẫn hợp lệ.

## 7. Đo trên chương trình thực tế mà không hiểu sai kết quả

Phân tích tiệm cận giúp dự đoán xu hướng; phép đo thực tế giúp kiểm chứng trên máy, dữ liệu và cách cài đặt cụ thể. Khi thực nghiệm, nên báo cả **kích thước dữ liệu**, **loại phép toán**, **số lần lặp**, **môi trường** và cách tổng hợp kết quả.

### Đo thời gian

Ví dụ sau dùng `timeit.repeat` để đo một hàm tìm tuyến tính. Chạy nhiều lần giúp giảm ảnh hưởng của một lần gọi quá ngắn; vẫn cần quan sát chênh lệch giữa các lần đo.

```python
from timeit import repeat


def contains_linear(values, target):
    return target in values


data = list(range(10_000))
target = -1  # không có trong danh sách -> phải quét hết

samples = repeat(
    lambda: contains_linear(data, target),
    repeat=5,
    number=100,
)

seconds_per_search = min(samples) / 100
print(f"Thời gian mỗi lần tìm: {seconds_per_search:.6f} giây")
```

Số in ra phụ thuộc máy, phiên Python, tải hệ thống và dữ liệu. `min(samples)` là một cách tham khảo mức thời gian ít nhiễu trong vài lượt đo, **không phải bảo đảm** cho mọi lần chạy. Với phép toán có hiệu ứng phụ, cần chuẩn bị lại dữ liệu phù hợp giữa các lượt thử; không so sánh một thao tác trên cấu trúc đã bị thay đổi với thao tác trên dữ liệu gốc.

### Đo dung lượng và bộ nhớ

```python
import sys

values = list(range(1_000))
print("Số phần tử:", len(values))
print("Kích thước nông của list (byte):", sys.getsizeof(values))
```

`sys.getsizeof(values)` chỉ cho biết dung lượng **nông của đối tượng list** theo phiên cài đặt đang dùng; nó không tự cộng kích thước của tất cả đối tượng được tham chiếu. Để ước lượng toàn bộ bộ nhớ hoặc bộ nhớ đỉnh, cần công cụ đo phù hợp với môi trường và cách tính rõ ràng; ví dụ công cụ theo dõi cấp phát bộ nhớ, profiler hay chỉ số bộ nhớ của tiến trình. Đặc biệt, đừng cộng `getsizeof` trên mọi đường tham chiếu một cách ngây thơ vì có thể tính trùng các đối tượng dùng chung.

### Quy tắc thực nghiệm có ý nghĩa

1. Tạo nhiều kích thước đầu vào, ví dụ `n = 1.000`, `10.000`, `100.000`; không suy ra tốc độ tăng trưởng từ một điểm đo.
2. Sử dụng dữ liệu phản ánh ca tốt, xấu và điển hình của ứng dụng; ví dụ tìm thấy ở đầu, ở cuối và không tìm thấy.
3. Nếu so sánh hai cấu trúc, giữ nhất quán ngữ nghĩa phép toán và dữ liệu đầu vào; báo thời gian xây dựng/chuyển đổi nếu ứng dụng phải chịu chi phí đó.
4. Đo cả thời gian và bộ nhớ; một cấu trúc nhanh hơn khi tra cứu có thể dùng RAM nhiều hơn.
5. Diễn giải theo giả định: thời gian đo là kết quả thực nghiệm, còn `O`, `Ω`, `Θ` mô tả tiệm cận theo mô hình phân tích.

## 8. Quy trình đặc tả kích thước và phép toán trước khi cài đặt

Hãy dùng mẫu sau khi phân tích một bài toán cấu trúc dữ liệu:

| Bước | Việc cần làm | Sản phẩm mong đợi |
| --- | --- | --- |
| 1. Mô hình hóa dữ liệu | Nêu thực thể, khóa, kiểu, quan hệ, trùng lặp và giới hạn | Định nghĩa chính xác dữ liệu cần lưu. |
| 2. Đo quy mô | Đặt `n`, `m`, `V`, `E`, độ dài khóa, số truy vấn... đúng bối cảnh | Bảng kích thước, cận trên và khả năng tăng trưởng. |
| 3. Liệt kê phép toán | Viết đầu vào, đầu ra, trường hợp biên, tần suất | Danh sách thao tác cần hỗ trợ. |
| 4. Ghi bất biến | Nêu quy tắc phải đúng trước/sau cập nhật | Tiêu chí kiểm tra tính đúng đắn. |
| 5. Phân tích chi phí | Đếm đơn vị thao tác, xét thời gian và bộ nhớ | Ước lượng theo biến kích thước, ghi giả định. |
| 6. So sánh và đo | Lựa chọn cấu trúc, thực nghiệm với workload mẫu | Lý do chọn thiết kế và các giới hạn đã kiểm chứng. |

### Bài tập tự kiểm tra

**Bài 1 — Chọn biến kích thước.** Một hệ thống có `2.000` người dùng, `50.000` quan hệ theo dõi và `10.000` lần hỏi "ai đang theo dõi người X?". Hãy đặt biến cho số người, số quan hệ và số truy vấn. Có thể dùng một biến `n` cho tất cả không?  
*Gợi ý:* phân biệt `V`, `E`, `q`; chi phí tra cứu lân cận phụ thuộc cách lưu đồ thị.

**Bài 2 — Đếm phép toán.** Dùng `find_first` tìm số `6` trong `[9, 4, 6, 7, 6]`. Hàm trả chỉ số và số so sánh nào? Nếu tìm số `1` thì sao?  
*Đáp án:* `(2, 3)` khi tìm `6`; `(-1, 5)` khi tìm `1`.

**Bài 3 — Chi phí ẩn.** Một chương trình có `n` chuỗi khóa, mỗi chuỗi dài tối đa `k` byte; cần xây bảng băm. Vì sao không nên tùy tiện ghi tổng thời gian bằng `O(n)` nếu hàm băm phải đọc toàn bộ byte của từng khóa?  
*Gợi ý:* trong trường hợp mỗi khóa dài `Θ(k)`, riêng việc băm ban đầu có thể mất `Θ(nk)` thời gian nếu mỗi byte được xử lý với chi phí hằng số.

**Bài 4 — Đúng phép toán.** Hai giải pháp đều được quảng cáo là "xóa `O(1)`": một giải pháp nhận sẵn tham chiếu tới nút của danh sách liên kết, giải pháp kia chỉ nhận giá trị cần xóa. Có thể so sánh trực tiếp không?  
*Gợi ý:* phải cộng chi phí tìm nút theo giá trị nếu đầu vào không chứa vị trí hay tham chiếu.

**Bài 5 — Bộ nhớ.** Một thuật toán nhận mảng có `n` phần tử và chỉ sử dụng vài biến đếm. Tại sao nó có thể có `O(1)` bộ nhớ phụ nhưng vẫn cần `O(n)` bộ nhớ để lưu dữ liệu đầu vào?  
*Gợi ý:* phân biệt bộ nhớ đã có và bộ nhớ mới được cấp cho phép toán.

---

**Ghi nhớ:** Trước khi nói một thao tác mất `O(1)`, `O(log n)` hay `O(n)`, hãy nói rõ **`n` đo gì**, **phép toán nhận gì và phải làm gì**, **giả định nào được dùng**, **bất biến nào cần giữ** và **đang tính thời gian hay bộ nhớ nào**. Đó là nền tảng để lựa chọn và đánh giá cấu trúc dữ liệu bằng những tiêu chí có thể kiểm chứng.
