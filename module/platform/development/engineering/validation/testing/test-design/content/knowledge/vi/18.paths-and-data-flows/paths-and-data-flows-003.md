# Vòng lặp với không lần, một lần, nhiều lần và giới hạn

Vòng lặp là cấu trúc điều khiển lặp lại một nhóm thao tác cho tới khi hết dữ liệu, điều kiện dừng được thỏa mãn hoặc đạt một giới hạn. Lỗi vòng lặp thường không xuất hiện ở trường hợp dữ liệu thông thường mà nằm tại các điểm biên: tập rỗng, chỉ có một phần tử, phần tử cuối, số lần lặp tối đa hoặc điều kiện dừng vừa đúng.

Một test chỉ chạy luồng với nhiều phần tử có thể bỏ sót lỗi khi không có dữ liệu. Một test chỉ chạy với tập rỗng có thể bỏ sót lỗi cập nhật trạng thái sau lần lặp đầu tiên. Vì vậy, thiết kế kiểm thử cần chủ động bao phủ **không lần, một lần, nhiều lần và các giới hạn của vòng lặp**. Đây là cách đơn giản nhưng hiệu quả để phát hiện lỗi lệch một đơn vị (*off-by-one*), bỏ sót hoặc xử lý trùng phần tử, dừng sai thời điểm và vòng lặp không kết thúc.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, các trường hợp này giúp chuyển quy tắc xử lý tập dữ liệu, luồng nghiệp vụ và điều kiện dừng thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Bài học tập trung vào cách chọn số lần lặp, kiểm tra giới hạn, theo dõi luồng dữ liệu qua từng vòng và xác minh vòng lặp kết thúc đúng.

## 1. Vòng lặp và số lần thực thi

Một vòng lặp thực hiện thân vòng lặp (*loop body*) nhiều lần theo một điều kiện hoặc một tập phần tử. Số lần thân vòng lặp được thực thi có thể là:

- **Không lần (0):** điều kiện không cho phép vào vòng lặp hoặc tập dữ liệu không có phần tử.
- **Một lần (1):** chỉ có một phần tử hoặc điều kiện trở thành sai ngay sau lần thực thi đầu tiên.
- **Nhiều lần (many):** có từ hai lần lặp trở lên; dữ liệu và trạng thái phải được xử lý xuyên suốt các lần.
- **Tại giới hạn:** số lần lặp hoặc kích thước dữ liệu nằm ngay dưới, đúng tại hoặc vượt giới hạn được quy định.

Số lần lặp không luôn bằng số lượng phần tử đầu vào. Vòng lặp có thể bỏ qua phần tử qua `continue`, dừng sớm bằng `break`, trả về khỏi hàm, gặp ngoại lệ hoặc chỉ xử lý những phần tử thỏa bộ lọc. Do đó, cần xác định rõ đang đo số lần thân vòng lặp chạy, số phần tử được xét, số phần tử được xử lý thành công hay số lần gọi một dịch vụ ngoài.

### Vì sao cần cả 0, 1 và nhiều lần?

| Số lần | Rủi ro thường phát hiện | Ví dụ |
|---|---|---|
| 0 | Xử lý tập rỗng sai, truy cập phần tử đầu tiên khi không có dữ liệu, không trả kết quả mặc định | Danh sách giao dịch rỗng |
| 1 | Lỗi khởi tạo, cập nhật lần đầu, điều kiện dừng và xử lý phần tử duy nhất | Một dòng hàng trong giỏ |
| Nhiều lần | Lỗi tích lũy, trạng thái còn sót, trùng/bỏ sót phần tử, thứ tự và tương tác giữa các lần | Nhiều dòng hàng hoặc nhiều trang kết quả |
| Biên dưới/trên | Lỗi so sánh `<`/`<=`, giới hạn số lần thử, chỉ số và dung lượng | Đúng số lượng tối đa cho phép |

Trường hợp nhiều lần nên có đủ phần tử để quan sát trạng thái được mang từ vòng trước sang vòng sau. Không cần dùng hàng triệu phần tử chỉ để chứng minh vòng lặp chạy nhiều lần; kiểm thử tải và hiệu năng có mục tiêu riêng.

## 2. Xác định điều gì đang được lặp

Trước khi thiết kế test, hãy mô tả đơn vị lặp. Có thể là:

- Phần tử trong mảng, danh sách, tập hợp hoặc bản ghi truy vấn.
- Số lần thử một thao tác.
- Trang kết quả hoặc lô dữ liệu (*batch*).
- Bước thời gian, chu kỳ hoặc sự kiện trong một luồng.
- Từng bản ghi trong một giao dịch hoặc từng dòng trong tệp.
- Các nút trong cây, cạnh trong đồ thị hoặc trạng thái trong một hành trình.

Đơn vị lặp quyết định cách tạo dữ liệu và cách đếm. Ví dụ, một trang có 20 phần tử có thể được xử lý trong một lần lặp trang và 20 lần lặp phần tử bên trong. Nếu chỉ ghi “vòng lặp chạy 20 lần”, người đọc có thể không biết đang nói đến vòng ngoài hay vòng trong.

### Ghi rõ đơn vị và số lần lặp

Với mỗi vòng lặp cần kiểm tra, hãy ghi:

1. Đơn vị lặp là gì?
2. Nguồn dữ liệu hoặc điều kiện điều khiển vòng lặp là gì?
3. Số lần lặp dự kiến trong từng test là bao nhiêu?
4. Có phần tử nào bị lọc, bỏ qua hoặc làm vòng lặp dừng sớm không?
5. Giới hạn tối thiểu, tối đa hoặc thời gian dừng là gì?
6. Kết quả nào cần được xác minh sau từng lần và sau toàn bộ vòng lặp?

Ví dụ: “Xử lý danh sách 3 giao dịch” cần nói rõ có 3 phần tử được duyệt, 3 lần gọi xử lý hay chỉ có 2 giao dịch được chấp nhận sau khi một giao dịch bị từ chối.

## 3. Các kiểu vòng lặp và cách tạo trường hợp 0, 1, nhiều lần

### Vòng lặp kiểm tra điều kiện trước (`while`)

Điều kiện được kiểm tra trước mỗi lần thực thi thân vòng lặp. Nếu điều kiện sai ngay từ đầu, thân vòng lặp chạy 0 lần.

```python
while has_next():
    item = next_item()
    process(item)
```

Các trường hợp:

- 0 lần: `has_next()` trả `False` ngay từ đầu.
- 1 lần: có đúng một phần tử; sau khi xử lý, `has_next()` trả `False`.
- Nhiều lần: có nhiều phần tử và điều kiện chỉ trở thành sai sau phần tử cuối.
- Không kết thúc: điều kiện luôn đúng hoặc trạng thái điều khiển không được cập nhật.

### Vòng lặp kiểm tra điều kiện sau (`do-while`)

Thân vòng lặp được thực hiện trước khi kiểm tra điều kiện, nên luôn chạy ít nhất một lần.

```c
do {
    process_next();
} while (has_next());
```

Với cấu trúc này, không thể tạo trường hợp thân vòng lặp chạy 0 lần chỉ bằng cách làm điều kiện ban đầu sai. Nếu nghiệp vụ cho phép không xử lý khi tập rỗng, cần kiểm tra điều kiện trước khi vào `do-while` hoặc chọn cấu trúc phù hợp. Test tập rỗng đặc biệt quan trọng vì nó vẫn có thể gọi `process_next()` một lần và truy cập dữ liệu không tồn tại.

### Vòng lặp theo số lần hoặc chỉ số (`for`)

Vòng lặp thường dựa vào bộ đếm hoặc phạm vi chỉ số:

```python
for index in range(len(items)):
    process(items[index])
```

Nếu `items` rỗng, `range(0)` không tạo lần lặp. Nếu có một phần tử, chỉ số hợp lệ duy nhất là 0. Với nhiều phần tử, chỉ số phải đi từ 0 đến `len(items) - 1`.

### Vòng lặp theo từng phần tử (`for-each`)

```python
for item in items:
    process(item)
```

Kiểu này thường dễ đọc và ít lỗi chỉ số hơn, nhưng vẫn cần test danh sách rỗng, một phần tử, nhiều phần tử, phần tử trùng, phần tử không hợp lệ và tập dữ liệu bị thay đổi trong khi duyệt.

### Vòng lặp lồng nhau

```python
for group in groups:
    for item in group.items:
        process(group, item)
```

Số lần vòng trong phụ thuộc từng nhóm. Có thể có nhóm rỗng, nhóm một phần tử và nhóm nhiều phần tử. Nếu vòng ngoài có 0 lần, vòng trong cũng không chạy. Nếu vòng ngoài chạy nhiều lần nhưng một số nhóm rỗng, tổng số lần vòng trong không đơn giản bằng tích số lượng hai tập.

## 4. Bộ trường hợp cơ bản: 0, 1 và nhiều lần

Với vòng lặp duyệt một tập phần tử, bắt đầu bằng ba lớp kích thước:

| Test condition | Số phần tử đầu vào | Số lần duyệt dự kiến | Mục tiêu |
|---|---:|---:|---|
| Tập rỗng | 0 | 0 | Xác minh kết quả rỗng và không truy cập phần tử |
| Một phần tử | 1 | 1 | Xác minh khởi tạo, xử lý và kết thúc sau phần tử duy nhất |
| Nhiều phần tử | 3 hoặc nhiều hơn | Tương ứng số phần tử nếu không có lọc/dừng sớm | Xác minh tích lũy, thứ tự và trạng thái giữa các lần |

Ba trường hợp này là điểm khởi đầu, không phải toàn bộ độ bao phủ. Cần bổ sung giới hạn, nhánh `break`/`continue`, lỗi giữa vòng lặp và các quy tắc dữ liệu có liên quan.

### Ví dụ: tính tổng các dòng hàng

```python
def total_amount(items):
    total = 0
    for item in items:
        total += item.price * item.quantity
    return total
```

Test cơ bản:

| ID | Đầu vào | Kết quả mong đợi |
|---|---|---:|
| SUM-00 | `[]` | `0` |
| SUM-01 | `[{price: 100, quantity: 2}]` | `200` |
| SUM-MANY | `[{price: 100, quantity: 2}, {price: 50, quantity: 3}, {price: 20, quantity: 1}]` | `370` |

Trường hợp nhiều phần tử xác minh tổng được tích lũy qua các lần. Có thể thêm test với số lượng 0, giá trị lớn, phần tử sai định dạng hoặc quy tắc làm tròn nếu thuộc hợp đồng của hàm.

### Ví dụ: lọc phần tử trước khi xử lý

```python
for order in orders:
    if order.is_valid:
        submit(order)
```

Tập đầu vào có thể không rỗng nhưng số lần gọi `submit` vẫn là 0 nếu mọi đơn không hợp lệ. Hãy phân biệt:

- Số lần vòng lặp duyệt `orders`.
- Số lần điều kiện `is_valid` được đánh giá.
- Số lần gọi `submit`.
- Số đơn được ghi nhận thành công.

Test cần đo đúng đại lượng gắn với yêu cầu.

## 5. Kiểm thử các giới hạn số lần lặp

Khi vòng lặp có giới hạn `L`, nên kiểm tra các giá trị xung quanh giới hạn:

\[
L-1,\quad L,\quad L+1
\]

Nếu miền cho phép có giá trị 0 hoặc 1, cũng cần bao phủ chúng theo quy tắc. Với giới hạn tối thiểu `M`, các giá trị đáng chú ý thường là `M-1`, `M` và `M+1` nếu chúng thuộc miền đầu vào hoặc cần bị từ chối.

Ví dụ, API cho phép xử lý tối đa 100 bản ghi mỗi lô:

| Số bản ghi | Kỳ vọng |
|---:|---|
| 0 | Xử lý theo chính sách tập rỗng; không tạo thao tác thừa |
| 1 | Chấp nhận một bản ghi hợp lệ |
| 99 | Chấp nhận nếu các điều kiện khác đạt |
| 100 | Chấp nhận đúng giới hạn |
| 101 | Từ chối hoặc chia lô theo hợp đồng; không âm thầm mất bản ghi |

Không phải mọi giới hạn đều có hành vi giống nhau. Một hệ thống có thể từ chối 101 bản ghi, hệ thống khác có thể tự chia thành nhiều lô. Expected result phải lấy từ hợp đồng.

### Giới hạn số lần lặp khác giới hạn kích thước đầu vào

Hai khái niệm cần phân biệt:

- **Giới hạn đầu vào:** số phần tử tối đa được chấp nhận.
- **Giới hạn lặp:** số lần một tiến trình được phép thực hiện, ví dụ số lần thử lại hoặc số trang được đọc.

Nếu một lô có 101 phần tử nhưng hệ thống xử lý theo từng lô 100, có thể có hai lần lặp lô và 101 lần lặp phần tử. Đừng dùng một con số duy nhất để mô tả cả hai.

## 6. Phát hiện lỗi lệch một đơn vị (off-by-one)

Lỗi *off-by-one* xảy ra khi vòng lặp thực hiện nhiều hơn hoặc ít hơn một lần so với quy tắc. Nguyên nhân thường là dùng nhầm `<` và `<=`, khởi tạo chỉ số sai hoặc cập nhật bộ đếm trước/sau khi xử lý.

Ví dụ lỗi:

```python
for index in range(0, len(items) + 1):
    process(items[index])
```

Với `n` phần tử, chỉ số hợp lệ là `0` đến `n - 1`. Vòng lặp trên cố truy cập `items[n]` ở lần cuối.

Ví dụ đúng:

```python
for index in range(0, len(items)):
    process(items[index])
```

Hoặc dùng `for item in items` để tránh quản lý chỉ số thủ công.

### Bảng kiểm tra chỉ số

Với danh sách có `n` phần tử và chỉ số bắt đầu từ 0:

| Kích thước | Chỉ số hợp lệ | Điều cần xác minh |
|---:|---|---|
| 0 | Không có | Không truy cập `items[0]` |
| 1 | `0` | Phần tử duy nhất được xử lý đúng một lần |
| 2 | `0, 1` | Phần tử đầu và cuối đều được xử lý |
| n | `0` đến `n-1` | Không bỏ sót và không truy cập `n` |

Nếu dùng chỉ số bắt đầu từ 1 hoặc API phân trang đánh số từ 1, cần mô tả rõ quy ước và kiểm tra điểm chuyển đổi giữa chỉ số nội bộ với chỉ số công khai.

### Kiểm tra cả hai phía của điều kiện

Với `while index < limit`, cần có test làm điều kiện đúng và test làm điều kiện sai. Để kiểm tra biên, dùng `index = limit - 1`, `index = limit` và các giá trị đầu vào tương ứng. Đừng chỉ kiểm tra một trường hợp lớn vì nó có thể không phát hiện lỗi tại điểm bằng giới hạn.

## 7. Điều kiện vào vòng lặp và điều kiện thoát

Một vòng lặp thường có:

- Điều kiện vào hoặc điều kiện tiếp tục.
- Trạng thái được cập nhật trong thân vòng lặp.
- Điều kiện thoát hoặc lệnh dừng sớm.
- Có thể có giới hạn số lần hoặc thời gian để bảo đảm kết thúc.

Khi thiết kế test, hãy xác định điều gì làm điều kiện đổi từ đúng sang sai. Nếu không có bước nào cập nhật dữ liệu điều khiển, vòng lặp có thể chạy vô hạn.

### Kiểm tra điều kiện ban đầu sai

Đây là cách tạo trường hợp 0 lần cho vòng `while` hoặc vòng lặp kiểm tra trước. Xác minh:

- Thân vòng lặp không được thực thi.
- Không có tác động phụ chỉ được phép khi đã vào vòng.
- Kết quả rỗng hoặc trạng thái ban đầu được trả về đúng.
- Không có truy cập dữ liệu hoặc gọi dịch vụ không cần thiết.

### Kiểm tra điều kiện trở thành sai sau lần đầu

Chuẩn bị dữ liệu hoặc trạng thái để thân vòng lặp chạy một lần, sau đó điều kiện dừng. Xác minh phần tử đầu được xử lý đầy đủ và không có lần thứ hai.

### Kiểm tra điều kiện trở thành sai sau nhiều lần

Chuẩn bị nhiều phần tử hoặc nhiều trạng thái chuyển tiếp. Xác minh mỗi phần tử được xử lý đúng, trạng thái được cập nhật và vòng lặp dừng ngay sau khi hoàn tất điều kiện cuối.

### Kiểm tra dừng sớm

Với `break`, `return` hoặc ngoại lệ, hãy đặt điều kiện dừng ở:

- Ngay phần tử đầu tiên.
- Một phần tử ở giữa.
- Phần tử cuối.
- Không xuất hiện trong toàn bộ dữ liệu.

Điều này giúp phát hiện trường hợp vòng lặp bỏ qua phần tử cần xử lý sau điểm dừng hoặc tiếp tục xử lý sau khi đã đạt điều kiện kết thúc.

## 8. Kiểm tra `break`, `continue` và `return`

Các lệnh điều khiển bên trong vòng lặp làm số lần xử lý thực tế khác số phần tử đầu vào.

### `break`: kết thúc vòng lặp ngay lập tức

```python
for item in items:
    if item.is_target:
        result = item
        break
```

Các test nên đặt phần tử mục tiêu ở vị trí đầu, giữa, cuối và không có trong danh sách. Xác minh kết quả đúng và các phần tử sau mục tiêu không được xử lý.

### `continue`: bỏ qua phần còn lại của lần lặp hiện tại

```python
for item in items:
    if not item.is_valid:
        continue
    process(item)
```

Test cần có tập gồm phần tử hợp lệ và không hợp lệ xen kẽ, phần tử không hợp lệ ở đầu/cuối và trường hợp tất cả đều bị bỏ qua. Xác minh phần tử hợp lệ không bị bỏ sót và bộ đếm/tổng chỉ cập nhật đúng cho phần tử được xử lý.

### `return`: thoát khỏi hàm, không chỉ vòng lặp

```python
def find_item(items, target):
    for item in items:
        if item.id == target:
            return item
    return None
```

Test cần bao phủ tìm thấy ở đầu, giữa, cuối và không tìm thấy. Ngoài kết quả trả về, cần xác minh không có thao tác sau vòng lặp bị bỏ qua sai hoặc thực thi ngoài ý muốn.

### Ngoại lệ trong vòng lặp

Nếu xử lý một phần tử có thể phát sinh ngoại lệ, cần xác định chính sách:

- Dừng toàn bộ vòng lặp và báo lỗi.
- Ghi nhận lỗi phần tử rồi tiếp tục phần tử sau.
- Retry phần tử hiện tại.
- Hoàn tác các phần tử đã xử lý trong cùng giao dịch.
- Lưu trạng thái tiến độ để tiếp tục sau.

Không nên chỉ kiểm tra ngoại lệ được ném ra. Cần kiểm tra dữ liệu đã xử lý trước đó, phần tử lỗi và phần tử sau lỗi có trạng thái đúng theo chính sách.

## 9. Kiểm thử dữ liệu được tích lũy qua các lần lặp

Một trong những lỗi phổ biến là biến tích lũy bị khởi tạo hoặc cập nhật sai vị trí. Ví dụ:

```python
def total(items):
    total_value = 0
    for item in items:
        total_value += item.amount
    return total_value
```

Nếu khởi tạo `total_value = 0` bên trong vòng lặp, mỗi lần sẽ ghi đè kết quả trước đó và hàm chỉ trả về giá trị của phần tử cuối. Trường hợp một phần tử vẫn có thể đạt nên test 0, 1 và nhiều lần giúp phát hiện lỗi này.

### Các kiểu luồng dữ liệu cần kiểm tra

- **Khởi tạo:** biến đếm, tổng, danh sách kết quả và trạng thái ban đầu được đặt đúng trước vòng lặp.
- **Đọc:** mỗi lần lặp lấy đúng phần tử hoặc sự kiện tiếp theo.
- **Biến đổi:** dữ liệu được chuẩn hóa hoặc tính toán đúng.
- **Cập nhật:** trạng thái tích lũy thay đổi đúng sau mỗi lần.
- **Ghi:** kết quả được lưu hoặc phát ra đúng số lần.
- **Kết thúc:** kết quả cuối phản ánh toàn bộ phần tử được xử lý theo chính sách.

### Bất biến cho vòng lặp

Với vòng lặp tính tổng, một bất biến có thể là: sau khi xử lý `k` phần tử đầu tiên, biến tổng bằng tổng giá trị của đúng `k` phần tử đó.

\[
total_k = \sum_{i=0}^{k-1} amount_i
\]

Sau khi kết thúc với `n` phần tử, kết quả phải bằng tổng của toàn bộ phần tử được xử lý. Với vòng lặp lọc, tổng hoặc danh sách kết quả chỉ bao gồm những phần tử thỏa điều kiện.

Không phải lúc nào cũng cần instrumentation để kiểm tra bất biến sau mỗi vòng trong production code. Có thể dùng test đơn vị, trace, spy hoặc kiểm tra kết quả trung gian trong test harness nếu phù hợp.

## 10. Vòng lặp với dữ liệu rỗng, null và dữ liệu sau lọc

Tập rỗng (`[]`) và giá trị không có (`null`/`None`) là hai đầu vào khác nhau. Một API có thể quy định `[]` là tập hợp hợp lệ không có phần tử, nhưng `null` là đầu vào không hợp lệ hoặc mang nghĩa “không cung cấp”.

Ví dụ:

| Đầu vào | Ý nghĩa có thể có | Cần xác minh |
|---|---|---|
| `[]` | Có danh sách nhưng không có phần tử | Vòng lặp 0 lần và kết quả rỗng đúng |
| `null` | Không cung cấp danh sách | Từ chối, dùng mặc định hoặc coi như rỗng theo hợp đồng |
| Danh sách một phần tử | Có đúng một mục | Xử lý đúng một lần |
| Danh sách nhiều phần tử | Có nhiều mục | Không bỏ sót/trùng và đúng thứ tự nếu yêu cầu |
| Danh sách chỉ có phần tử bị lọc | Có dữ liệu nguồn nhưng không có dữ liệu sau lọc | Số lần xử lý có thể bằng 0 |
| Danh sách có phần tử hợp lệ xen kẽ | Một phần được xử lý | Chỉ xử lý các phần tử đạt điều kiện |

### Phân biệt kích thước nguồn và kích thước sau lọc

Giả sử có 5 giao dịch nhưng chỉ 2 giao dịch ở trạng thái `PENDING`. Vòng lặp ngoài có thể duyệt 5 lần, còn thao tác gửi thanh toán chỉ được gọi 2 lần. Test cần xác định yêu cầu đang nói về số lần duyệt hay số giao dịch được xử lý.

### Kiểm tra dữ liệu thay đổi trong khi duyệt

Nếu một vòng lặp xóa hoặc thêm phần tử vào chính tập dữ liệu đang duyệt, có thể bỏ sót hoặc xử lý trùng phần tử tùy cấu trúc dữ liệu và ngôn ngữ. Cần xác định hành vi được hỗ trợ:

- Duyệt trên snapshot cố định.
- Duyệt trên collection sống có thể thay đổi.
- Tạo danh sách kết quả riêng rồi cập nhật sau.
- Dùng iterator/cursor có quy tắc nhất quán riêng.

Test nên xác minh phần tử thêm mới có được xử lý trong cùng lượt hay ở lượt sau, phần tử bị xóa có còn được xử lý không và thứ tự có được bảo toàn không.

## 11. Vòng lặp lồng nhau và số lần xử lý

Với hai vòng lặp lồng nhau, số lần thân vòng trong có thể phụ thuộc vào từng phần tử vòng ngoài.

```python
for group in groups:
    for item in group.items:
        process(group, item)
```

Các tình huống đại diện:

| Vòng ngoài | Các tập con ở vòng trong | Điều cần xác minh |
|---|---|---|
| 0 lần | Không có nhóm | Không gọi xử lý phần tử |
| 1 lần | Nhóm rỗng | Vòng trong 0 lần |
| 1 lần | Nhóm có 1 phần tử | Vòng trong 1 lần |
| 1 lần | Nhóm có nhiều phần tử | Xử lý mọi phần tử của nhóm |
| Nhiều lần | Mỗi nhóm rỗng | Không có xử lý phần tử nhưng vòng ngoài vẫn chạy |
| Nhiều lần | Nhóm có kích thước khác nhau | Tổng số xử lý bằng tổng số phần tử của các nhóm |

Không nên chỉ dùng trường hợp mọi nhóm đều có cùng số phần tử. Dữ liệu có nhóm rỗng, một phần tử và nhiều phần tử giúp phát hiện lỗi phụ thuộc giữa vòng ngoài và vòng trong, ví dụ biến tích lũy bị đặt sai phạm vi.

### Tránh bùng nổ tổ hợp

Với vòng lặp lồng nhiều cấp, không nhất thiết kiểm tra mọi tổ hợp kích thước. Chọn các trường hợp có ý nghĩa:

- Vòng ngoài 0, 1 và nhiều lần.
- Vòng trong 0, 1 và nhiều lần.
- Các tập con có kích thước khác nhau.
- Biên tổng số phần tử hoặc giới hạn lồng nhau.
- Dừng sớm ở vòng trong và vòng ngoài.
- Tác động tích lũy qua nhiều nhóm.

Nếu số phần tử tạo ra nhiều tổ hợp, dùng phân lớp tương đương, giá trị biên và phân tích rủi ro để chọn tập test.

## 12. Vòng lặp phân trang và xử lý theo lô

Phân trang (*pagination*) và xử lý theo lô là các ví dụ phổ biến của vòng lặp trong hệ thống nghiệp vụ.

### Phân trang

Một tiến trình có thể lấy trang tiếp theo cho đến khi không còn dữ liệu hoặc không còn cursor. Các trường hợp cần xem xét:

- Không có kết quả: 0 trang dữ liệu hoặc một phản hồi trang rỗng tùy hợp đồng.
- Một trang có một phần tử.
- Một trang có nhiều phần tử.
- Số phần tử nhỏ hơn kích thước trang.
- Đúng bằng kích thước trang.
- Nhiều hơn kích thước trang đúng một phần tử.
- Số phần tử chia hết cho kích thước trang.
- Trang cuối chỉ có một phần hoặc rỗng.
- Cursor lặp lại hoặc không tiến triển.

Ví dụ, kích thước trang là 20:

| Tổng bản ghi | Số trang dữ liệu dự kiến | Điểm cần kiểm tra |
|---:|---:|---|
| 0 | 0 hoặc 1 trang rỗng theo API | Không lặp vô hạn khi không có cursor tiếp theo |
| 1 | 1 | Bản ghi duy nhất xuất hiện một lần |
| 19 | 1 | Trang cuối ít hơn kích thước tối đa |
| 20 | 1 | Đúng kích thước trang |
| 21 | 2 | Trang thứ hai có đúng 1 bản ghi |
| 40 | 2 | Số lượng chia hết cho kích thước trang |
| 41 | 3 | Trang cuối có đúng 1 bản ghi |

Hợp đồng có thể trả một trang rỗng cuối cùng để xác nhận hết dữ liệu, hoặc cung cấp `has_next=false`/cursor rỗng để dừng ngay. Test cần theo đúng quy tắc của API và xác minh không có bản ghi trùng hoặc bị bỏ sót giữa các trang.

### Xử lý theo lô

Nếu hệ thống xử lý tối đa `B` bản ghi mỗi lô, hãy kiểm tra:

- 0 bản ghi.
- 1 bản ghi.
- `B-1`, `B`, `B+1` bản ghi.
- Nhiều hơn một lô đầy đủ.
- Lô cuối có ít bản ghi.
- Lỗi ở bản ghi đầu, giữa và cuối lô.
- Retry một lô sau lỗi và bảo đảm không xử lý trùng.

Xác định transaction boundary: một lô thành công hoặc thất bại toàn bộ, hay từng bản ghi được commit độc lập. Expected result về số bản ghi đã xử lý, số lỗi và khả năng tiếp tục phải phản ánh chính sách đó.

## 13. Vòng lặp retry và giới hạn thử lại

Vòng lặp retry thường lặp lại một thao tác khi gặp lỗi tạm thời. Đây là khu vực có rủi ro cao vì có thể tạo cuộc gọi trùng, làm tăng tải hoặc retry vô hạn.

Ví dụ:

```python
for attempt in range(1, max_attempts + 1):
    result = call_service()
    if result.success:
        return result
    if not result.retryable:
        break

raise ServiceUnavailable()
```

### Phân biệt số lần thử và số lần retry

Hai cách định nghĩa thường bị nhầm:

- `max_attempts = 3`: tối đa 3 lần gọi tổng cộng, bao gồm lần đầu.
- `max_retries = 3`: có thể là 1 lần gọi ban đầu cộng tối đa 3 lần thử lại, tổng cộng 4 lần.

Tên cấu hình không đủ để suy ra ý nghĩa. Cần xác nhận hợp đồng và ghi rõ số lần gọi thực tế trong expected result.

### Ma trận test retry

Giả sử quy tắc là tối đa 3 lần thử tổng cộng:

| ID | Kết quả từng lần gọi | Số lần gọi mong đợi | Kết quả cuối |
|---|---|---:|---|
| RETRY-01 | Thành công ngay lần đầu | 1 | Thành công |
| RETRY-02 | Lần 1 thất bại tạm thời, lần 2 thành công | 2 | Thành công |
| RETRY-03 | Hai lần đầu thất bại tạm thời, lần 3 thành công | 3 | Thành công |
| RETRY-04 | Cả 3 lần đều thất bại tạm thời | 3 | Dừng và báo lỗi theo hợp đồng |
| RETRY-05 | Lỗi không được retry ngay lần đầu | 1 | Dừng và trả lỗi phù hợp |

Nếu cấu hình cho phép 0 lần thử, phải xác định liệu điều đó có nghĩa không gọi dịch vụ hay vẫn thực hiện một lần ban đầu. Trường hợp này thường cho thấy cần đặt tên và định nghĩa cấu hình rõ ràng.

### Kiểm tra backoff và deadline

Nếu retry có thời gian chờ tăng dần, kiểm tra:

- Thời gian chờ đầu tiên và cách tăng.
- Giới hạn chờ tối đa.
- Tổng thời gian không vượt deadline nghiệp vụ.
- Không retry sau khi đã hết hạn hoặc yêu cầu bị hủy.
- Có jitter nếu yêu cầu thiết kế quy định.

Nên dùng clock hoặc scheduler giả lập để kiểm tra thời gian. Tránh để test chờ thật lâu hoặc phụ thuộc vào tải máy. Nếu kiểm tra deadline, xác định cách xử lý khi thời điểm thử lại đúng bằng deadline và sau deadline.

### Retry phải an toàn với tác động phụ

Nếu một lần gọi đã được xử lý ở phía dịch vụ nhưng phản hồi bị mất, lần retry có thể gửi lại cùng yêu cầu. Test cần xác minh idempotency key hoặc cơ chế tương đương ngăn tạo giao dịch, đơn hàng hay tác động tài chính trùng.

## 14. Kiểm tra vòng lặp có điều kiện dữ liệu thay đổi

Điều kiện vòng lặp có thể phụ thuộc vào dữ liệu được cập nhật trong thân vòng. Cần xác minh dữ liệu điều khiển được cập nhật đúng và không bị dùng phiên bản cũ.

Ví dụ:

```python
while queue:
    job = queue.pop(0)
    process(job)
```

Các test cần kiểm tra:

- Hàng đợi rỗng ban đầu: 0 lần.
- Hàng đợi có một job: 1 lần rồi kết thúc.
- Hàng đợi có nhiều job: tất cả được xử lý đúng thứ tự theo hợp đồng.
- Job tạo thêm job: xác định job mới có được xử lý trong cùng lượt hay không.
- Job lỗi: xác định có bị đưa lại hàng đợi, chuyển dead-letter hay làm dừng vòng lặp.
- Consumer không thể lấy job: bảo đảm có cơ chế dừng hoặc timeout.

Nếu vòng lặp đọc từ queue hoặc stream vô hạn, “nhiều lần” không có nghĩa là phải tiêu thụ toàn bộ. Cần xác định điều kiện dừng, thời hạn, cancellation token hoặc giới hạn batch.

## 15. Vòng lặp không kết thúc và điều kiện tiến triển

Vòng lặp có nguy cơ không kết thúc nếu điều kiện luôn đúng, bộ đếm không thay đổi hoặc dữ liệu tiếp theo không tiến triển.

Ví dụ lỗi:

```python
index = 0
while index < len(items):
    process(items[index])
    # Thiếu index += 1
```

Vòng lặp luôn xử lý phần tử đầu tiên và không kết thúc khi danh sách không rỗng.

### Xác định điều kiện tiến triển

Một vòng lặp có thể cần một biến tiến triển (*loop variant*) giảm dần hoặc một trạng thái thay đổi để tiến gần tới điều kiện dừng. Ví dụ:

- Chỉ số tăng một sau mỗi phần tử.
- Số phần tử chưa xử lý giảm.
- Số lần thử còn lại giảm.
- Cursor chuyển sang vị trí tiếp theo.
- Thời gian hiện tại tiến tới deadline.

Test cần xác minh tiến triển thực tế. Chỉ đặt timeout không đủ để chứng minh vòng lặp xử lý đúng; timeout chỉ là cơ chế bảo vệ test khỏi treo.

### Kiểm tra timeout có kiểm soát

Với vòng lặp có thể chờ sự kiện, dùng timeout hữu hạn và điều kiện chờ xác định. Khi timeout xảy ra, ghi lại:

- Trạng thái cuối.
- Số lần lặp hoặc số lần polling.
- Cursor/offset hoặc ID phần tử cuối.
- Thời điểm bắt đầu/kết thúc.
- Log và correlation ID liên quan.

Không nên dùng timeout quá dài khiến bộ test bị treo lâu, hoặc quá ngắn khiến test thất bại do biến động môi trường bình thường. Ngưỡng phải xuất phát từ SLA hoặc giới hạn kiểm thử.

## 16. Thứ tự, tính duy nhất và xử lý đúng một lần

Khi vòng lặp xử lý nhiều phần tử, tổng số phần tử đúng chưa đủ. Có thể có một phần tử bị xử lý hai lần trong khi phần tử khác bị bỏ qua, làm số lượng tổng vẫn giống kỳ vọng.

Với đầu vào có định danh duy nhất, hãy xác minh:

- Mỗi ID được xử lý đúng số lần theo hợp đồng.
- Không có ID bị bỏ sót.
- Không có ID bị lặp nếu xử lý đúng một lần được yêu cầu.
- Thứ tự được giữ nếu nghiệp vụ yêu cầu tuần tự.
- Nếu xử lý song song, kết quả cuối vẫn đúng và các bất biến được bảo toàn.

Ví dụ với đầu vào `[A, B, C]`, chỉ kiểm tra số lần gọi bằng 3 là chưa đủ. Cần xác minh tập ID đã xử lý đúng là `{A, B, C}` và thứ tự `[A, B, C]` nếu thứ tự có ý nghĩa.

### Xử lý song song khác xử lý tuần tự

Một vòng lặp có thể phân phối phần tử cho nhiều worker. Khi đó, thứ tự hoàn tất có thể khác thứ tự đầu vào. Expected result cần phân biệt:

- Thứ tự gửi công việc.
- Thứ tự bắt đầu xử lý.
- Thứ tự hoàn tất.
- Thứ tự ghi kết quả.

Chỉ yêu cầu thứ tự nếu hợp đồng nghiệp vụ quy định. Dù chạy song song, vẫn cần kiểm tra không trùng, không mất phần tử và không vi phạm giới hạn tài nguyên.

## 17. Thiết kế test case từ số lần lặp

Một test case vòng lặp cần mô tả được trạng thái đầu vào, số lần thân vòng lặp dự kiến, cách dừng và kết quả quan sát.

### Mẫu test case

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã test case duy nhất |
| Yêu cầu / quy tắc | Quy tắc xử lý tập dữ liệu, số lần thử hoặc giới hạn |
| Vòng lặp / đơn vị lặp | Vòng lặp nào và mỗi lần xử lý đối tượng gì |
| Dữ liệu ban đầu | Tập phần tử, số lượng hoặc trạng thái ban đầu |
| Số lần dự kiến | 0, 1, nhiều lần hoặc giá trị biên cụ thể |
| Điều kiện tiếp tục | Điều kiện vào/tiếp tục vòng lặp |
| Điều kiện dừng | Hết dữ liệu, đạt giới hạn, `break`, timeout hoặc lỗi |
| Thao tác mỗi lần | Đọc, biến đổi, ghi, gọi dịch vụ hoặc cập nhật trạng thái |
| Kết quả mong đợi | Giá trị cuối, số lần gọi, phần tử được xử lý và trạng thái |
| Bất biến | Điều kiện phải đúng trong và sau vòng lặp |
| Bằng chứng | Log, ID phần tử, bộ đếm, request và trạng thái sau xử lý |

### Ví dụ test case cho vòng lặp xử lý hóa đơn

Giả sử mỗi hóa đơn có danh sách dòng hàng và hệ thống tính tổng trước khi lưu.

| ID | Số dòng | Nội dung | Kết quả mong đợi |
|---|---:|---|---|
| INV-00 | 0 | Hóa đơn không có dòng hàng | Từ chối hoặc trả tổng 0 theo quy tắc; không lưu hóa đơn không hợp lệ nếu bị cấm |
| INV-01 | 1 | Một dòng hợp lệ | Tổng bằng đúng thành tiền dòng đó |
| INV-MANY | 3 | Nhiều dòng có số lượng và đơn giá khác nhau | Tổng bằng tổng các dòng; mỗi dòng được tính một lần |
| INV-BOUND-1 | B-1 | Ít hơn giới hạn một dòng | Chấp nhận nếu các điều kiện khác đạt |
| INV-BOUND | B | Đúng giới hạn dòng | Chấp nhận đúng giới hạn |
| INV-BOUND+1 | B+1 | Vượt giới hạn một dòng | Từ chối hoặc xử lý theo hợp đồng; không mất dòng âm thầm |

Trong bảng, `B` là giới hạn số dòng được cấu hình hoặc quy định. Test thực tế phải ghi giá trị cụ thể của B và dữ liệu để có thể tái hiện.

### Mẫu bảng theo dõi từng lần lặp

| Iteration | Phần tử/ID | Điều kiện trước | Thao tác | Trạng thái sau | Kết quả |
|---:|---|---|---|---|---|
| 1 | `item-A` | Hợp lệ | Xử lý A | Đã xử lý | Thành công |
| 2 | `item-B` | Không hợp lệ | Bỏ qua theo quy tắc | Chưa xử lý | Bị từ chối |
| 3 | `item-C` | Hợp lệ | Xử lý C | Đã xử lý | Thành công |

Bảng theo dõi giúp phân biệt số lần duyệt với số lần xử lý thành công và làm rõ lỗi xảy ra ở lần nào.

## 18. Quy trình thiết kế test cho vòng lặp

1. **Xác định vòng lặp và đơn vị lặp.** Nêu rõ đang duyệt phần tử, trang, batch, sự kiện hay số lần thử.
2. **Xác định điều kiện vào và điều kiện dừng.** Ghi điều kiện ban đầu, điều kiện tiếp tục, `break`, `return`, timeout hoặc giới hạn.
3. **Xác định số lần lặp cơ bản.** Chuẩn bị 0, 1 và nhiều lần theo đúng cấu trúc vòng lặp.
4. **Xác định giới hạn.** Chọn giá trị ngay dưới, đúng tại và ngay trên giới hạn; làm rõ giới hạn đầu vào với giới hạn số lần thực thi.
5. **Phân tích luồng dữ liệu.** Kiểm tra khởi tạo, đọc, biến đổi, cập nhật, ghi và tích lũy qua từng lần.
6. **Bổ sung nhánh điều khiển.** Đặt `break`, `continue`, `return` hoặc lỗi ở đầu, giữa, cuối và trường hợp không xuất hiện.
7. **Kiểm tra dữ liệu đặc biệt.** Tập rỗng, `null`, phần tử sai, trùng, sau lọc và dữ liệu thay đổi trong khi duyệt.
8. **Kiểm tra vòng lặp lồng nhau hoặc phân trang.** Chọn tổ hợp kích thước có ý nghĩa và xác minh tổng số phần tử.
9. **Kiểm tra retry và tiến triển.** Xác định số lần gọi tối đa, backoff, deadline, idempotency và điều kiện kết thúc.
10. **Xác định oracle.** Ghi số lần lặp, tập ID được xử lý, thứ tự, trạng thái cuối và bất biến.
11. **Ghi test case và bằng chứng.** Liên kết với yêu cầu, dữ liệu, lần lặp và kết quả mong đợi.
12. **Rà soát rủi ro.** Ưu tiên lỗi có thể gây mất dữ liệu, xử lý trùng, vượt giới hạn, chi phí ngoài ý muốn hoặc vòng lặp không kết thúc.

## 19. Sai lầm thường gặp

- **Chỉ kiểm tra nhiều phần tử.** Bỏ sót trường hợp rỗng và một phần tử.
- **Nhầm tập rỗng với `null`.** Hai đầu vào có thể có hợp đồng khác nhau.
- **Không phân biệt số lần duyệt và số lần xử lý.** Bộ lọc, `continue` và `break` làm hai con số khác nhau.
- **Chỉ kiểm tra số lượng đầu ra.** Có thể một phần tử bị trùng và một phần tử khác bị mất.
- **Không kiểm tra biên `L-1`, `L`, `L+1`.** Dễ bỏ sót lỗi `<`/`<=` và giới hạn sai.
- **Không kiểm tra điều kiện dừng ban đầu.** Vòng `while` có thể cần 0 lần nhưng test chỉ chạy khi điều kiện đúng.
- **Dùng cấu trúc `do-while` nhưng mong đợi 0 lần.** Thân vòng lặp luôn chạy ít nhất một lần.
- **Khởi tạo biến tích lũy sai vị trí.** Kết quả bị ghi đè ở mỗi lần lặp.
- **Không kiểm tra dừng sớm.** Vòng lặp có thể xử lý thêm phần tử sau khi đã đạt mục tiêu.
- **Retry không giới hạn hoặc đếm sai lần thử.** Có thể gây tải lớn và thao tác lặp.
- **Chờ thời gian thật trong test.** Test chậm, chập chờn và khó tái hiện.
- **Chỉ dùng timeout để phát hiện vòng lặp vô hạn.** Không xác minh được điều kiện tiến triển hoặc kết quả đúng.
- **Không xác định transaction boundary trong batch.** Không rõ dữ liệu đã commit một phần hay toàn bộ.
- **Giả định thứ tự hoàn tất bằng thứ tự đầu vào.** Sai với xử lý song song.
- **Không lưu ID và dấu vết từng lần lặp.** Khó tìm phần tử bị mất, trùng hoặc lỗi giữa chừng.

## 20. Tự rà soát trước khi thực thi

Trước khi bàn giao test case vòng lặp, hãy xác nhận:

- Đơn vị lặp và vòng lặp cụ thể đã được xác định.
- Có trường hợp 0, 1 và nhiều lần phù hợp với loại vòng lặp.
- Với vòng `do-while`, đã xét việc thân vòng luôn chạy ít nhất một lần.
- Giới hạn dưới/trên và các giá trị sát biên đã được kiểm tra.
- Điều kiện vào, điều kiện tiếp tục và điều kiện dừng rõ ràng.
- `break`, `continue`, `return` và ngoại lệ được kiểm tra khi có.
- Dữ liệu rỗng, `null`, sau lọc, trùng và thay đổi trong lúc duyệt được phân biệt.
- Biến đếm, biến tích lũy và trạng thái được cập nhật đúng qua các lần.
- Số phần tử được duyệt, được xử lý và thành công được đo riêng khi cần.
- Vòng lặp lồng nhau, phân trang, batch hoặc retry có giới hạn và oracle rõ.
- Có bằng chứng không mất, không trùng và đúng thứ tự khi yêu cầu.
- Có cơ chế phát hiện không tiến triển hoặc không kết thúc với timeout phù hợp.
- Mỗi test case có dữ liệu, expected result, nguồn oracle và liên kết truy vết.

Bao phủ vòng lặp bằng các trường hợp không lần, một lần, nhiều lần và tại giới hạn giúp phát hiện những lỗi khó thấy trong luồng dữ liệu thông thường. Khi xác định đúng đơn vị lặp, điều kiện dừng, trạng thái tích lũy và số lần xử lý thực tế, nhóm có thể thiết kế test ngắn gọn nhưng đủ sức kiểm tra việc duyệt dữ liệu, xử lý theo lô, phân trang và retry một cách chính xác.
