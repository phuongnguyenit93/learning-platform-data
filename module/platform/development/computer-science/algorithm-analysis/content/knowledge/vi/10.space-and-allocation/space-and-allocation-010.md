# Đệ quy đuôi và điều kiện để thực sự giảm bộ nhớ

Đệ quy giúp mô tả một bài toán bằng cách giải quyết một trường hợp nhỏ hơn của chính bài toán đó. Tuy nhiên, mỗi lời gọi hàm thường tạo thêm một khung ngăn xếp (stack frame) để lưu tham số, biến cục bộ và vị trí tiếp tục thực thi. Nếu độ sâu đệ quy tăng theo kích thước đầu vào `n`, bộ nhớ ngăn xếp cũng có thể tăng theo `n`.

Đệ quy đuôi là một dạng đệ quy trong đó lời gọi đệ quy là thao tác cuối cùng của hàm. Dạng viết này tạo điều kiện cho trình biên dịch hoặc runtime loại bỏ khung gọi hiện tại và tái sử dụng khung đó cho lời gọi tiếp theo. Kỹ thuật này được gọi là tối ưu hóa lời gọi đuôi (tail-call optimization, TCO). Chỉ viết hàm theo dạng đệ quy đuôi chưa đủ để giảm bộ nhớ; môi trường thực thi phải thực sự hỗ trợ và áp dụng TCO.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Bài học này tập trung vào quan hệ giữa vị trí lời gọi đệ quy, cách runtime quản lý stack frame và điều kiện để đệ quy đuôi giảm được bộ nhớ ngăn xếp.

## 1. Vì sao đệ quy thường dùng thêm bộ nhớ?

Khi một hàm gọi chính nó, lời gọi hiện tại chưa thể kết thúc ngay. Chương trình cần ghi nhớ thông tin để quay lại sau khi lời gọi con trả về. Thông tin đó thường được lưu trong một stack frame, bao gồm:

- Tham số và biến cục bộ còn cần dùng.
- Địa chỉ hoặc trạng thái để tiếp tục thực thi sau lời gọi.
- Thông tin quản lý lời gọi như thanh ghi được lưu, dữ liệu phục vụ xử lý ngoại lệ hoặc gỡ lỗi.

Các frame được xếp chồng lên nhau. Nếu mỗi lời gọi tạo một frame có kích thước hằng số và độ sâu đệ quy lớn nhất là `d`, bộ nhớ ngăn xếp thường là `O(d)`.

Ví dụ, tính giai thừa theo định nghĩa đệ quy:

```python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
```

Khi `factorial(4)` chạy, các lời gọi được mở rộng theo thứ tự:

```text
factorial(4)
  cần chờ 4 * factorial(3)
    cần chờ 3 * factorial(2)
      cần chờ 2 * factorial(1)
        trả về 1
      trả về 2 * 1
    trả về 3 * 2
  trả về 4 * 6
```

Mỗi lời gọi phải chờ kết quả của lời gọi tiếp theo rồi mới thực hiện phép nhân đang chờ. Độ sâu tối đa tỷ lệ với `n`, nên bộ nhớ ngăn xếp là `O(n)` trong mô hình mỗi frame có kích thước hằng số.

## 2. Thế nào là lời gọi ở vị trí đuôi?

Một lời gọi hàm nằm ở **vị trí đuôi** (tail position) nếu sau khi lời gọi đó hoàn tất, hàm hiện tại không còn công việc nào phải thực hiện và chỉ trả lại kết quả của lời gọi.

Ví dụ, lời gọi sau nằm ở vị trí đuôi:

```python
def process(n):
    if n == 0:
        return 0
    return process(n - 1)
```

Ở nhánh đệ quy, hàm trả về trực tiếp kết quả của `process(n - 1)`. Không có phép tính nào cần thực hiện sau khi lời gọi con trả về.

Ngược lại, lời gọi trong ví dụ sau không ở vị trí đuôi:

```python
def sum_to(n):
    if n == 0:
        return 0
    return n + sum_to(n - 1)
```

Sau khi `sum_to(n - 1)` trả về, hàm hiện tại vẫn phải cộng thêm `n`. Phép cộng đang chờ khiến lời gọi con không phải thao tác cuối cùng.

Một cách nhận biết nhanh:

| Câu lệnh trả về | Có phải lời gọi đuôi? | Lý do |
|---|---|---|
| `return f(x)` | Có, nếu không có công việc dọn dẹp còn phải chạy | Trả thẳng kết quả của lời gọi |
| `return 1 + f(x)` | Không | Còn phép cộng sau lời gọi |
| `return f(x) * 2` | Không | Còn phép nhân sau lời gọi |
| `return f(x)` trong nhánh cuối của điều kiện | Có thể | Nhánh đó trả trực tiếp kết quả |
| `y = f(x); return y` | Về ngữ nghĩa có thể là đuôi nếu không có xử lý xen giữa | Việc gán đơn thuần không tạo công việc hậu xử lý, tùy ngôn ngữ và compiler |

Một hàm có thể có nhiều lời gọi ở vị trí đuôi, chẳng hạn mỗi nhánh điều kiện trả về kết quả của một hàm khác. TCO có thể áp dụng cho cả lời gọi đuôi đến hàm khác, không chỉ lời gọi đệ quy đến chính nó; việc hỗ trợ lời gọi đuôi giữa các hàm phụ thuộc ngôn ngữ và runtime.

## 3. Chuyển đệ quy thường thành đệ quy đuôi

Một cách phổ biến là đưa phần kết quả đang tích lũy vào tham số phụ. Tham số đó được gọi là accumulator.

### Giai thừa với accumulator

Trong các ví dụ dưới đây, giả sử `n` là số nguyên không âm và lời gọi ban đầu dùng accumulator mặc định `1`.

Phiên bản đệ quy thường:

```python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
```

Phiên bản đệ quy đuôi:

```python
def factorial_tail(n, acc=1):
    if n <= 1:
        return acc
    return factorial_tail(n - 1, n * acc)
```

Ở mỗi bước, `acc` lưu tích của các số đã xử lý. Khi `n` đạt trường hợp cơ sở, kết quả đã có sẵn trong `acc`. Lời gọi `factorial_tail(...)` là thao tác cuối cùng của nhánh đệ quy.

Với `n ≥ 1`, bất biến của hàm là:

\[
acc \cdot n! = N!
\]

trong đó `N` là giá trị đầu vào ban đầu. Khi `n = 1`, `acc = N!`, nên hàm trả về đúng kết quả. Có thể dùng quy nạp theo số bước còn lại để chứng minh tính đúng đắn.

### Tổng các số từ 1 đến n

Phiên bản đệ quy thường giữ phép cộng chờ ở mỗi frame:

```python
def sum_to(n):
    if n == 0:
        return 0
    return n + sum_to(n - 1)
```

Đưa tổng tạm thời vào accumulator tạo ra lời gọi đuôi:

```python
def sum_to_tail(n, acc=0):
    if n == 0:
        return acc
    return sum_to_tail(n - 1, acc + n)
```

Trong cả hai phiên bản, số bước tính toán là `Θ(n)` nếu mỗi phép cộng có chi phí hằng số. Khác biệt tiềm năng nằm ở bộ nhớ ngăn xếp: phiên bản thường cần `O(n)` frame; phiên bản đuôi có thể dùng `O(1)` stack nếu runtime loại bỏ lời gọi đuôi.

## 4. Đệ quy đuôi chưa tự động làm giảm bộ nhớ

Điểm quan trọng nhất là phân biệt hai khái niệm:

- **Đệ quy đuôi** là đặc điểm của cấu trúc chương trình: lời gọi nằm ở vị trí cuối cùng.
- **Tối ưu hóa lời gọi đuôi (TCO)** là hành vi của trình biên dịch hoặc runtime: không tạo thêm frame cho lời gọi đuôi mà tái sử dụng frame hiện tại hoặc chuyển điều khiển theo cách tương đương.

Nếu chương trình có đệ quy đuôi nhưng runtime vẫn tạo một frame mới cho mỗi lời gọi, độ sâu stack vẫn tăng theo số lần gọi. Ví dụ, Python cho phép viết `factorial_tail` như trên nhưng không thực hiện TCO tự động. Với đầu vào đủ lớn, hàm vẫn có thể gặp giới hạn độ sâu đệ quy.

Khi TCO thực sự được áp dụng, runtime có thể biến lời gọi đuôi thành bước nhảy đến đầu hàm hoặc hàm đích, cập nhật tham số và tái sử dụng vùng frame hiện tại. Do không tích lũy các frame cũ, độ sâu stack không tăng theo số lần lặp của lời gọi đuôi.

## 5. Điều kiện để lời gọi đuôi thực sự giảm bộ nhớ

Để đạt mức sử dụng stack hằng số, cần đồng thời thỏa mãn các điều kiện sau:

1. **Lời gọi nằm ở vị trí đuôi trên mọi đường thực thi liên quan.** Sau lời gọi không còn phép tính, xử lý kết quả hoặc công việc dọn dẹp phải thực hiện trong frame hiện tại.
2. **Ngôn ngữ hoặc runtime hỗ trợ TCO.** Cú pháp đệ quy đuôi không tự buộc runtime loại bỏ frame.
3. **Trình biên dịch thực sự áp dụng tối ưu hóa.** Một số compiler chỉ tối ưu trong điều kiện nhất định, tùy mức tối ưu, quy ước gọi hàm và kiến trúc đích.
4. **Không có ngữ nghĩa cần giữ frame cũ.** Một số cơ chế như xử lý ngoại lệ, khối `finally`, destructor hoặc công cụ cần giữ đầy đủ stack trace có thể ngăn cản hoặc giới hạn tối ưu trong một số ngôn ngữ và triển khai.
5. **Mỗi frame được tái sử dụng có kích thước hữu hạn không tăng theo số bước.** Nếu mỗi bước tạo thêm dữ liệu và giữ lại trên heap, tổng bộ nhớ vẫn có thể tăng.

Một số ngôn ngữ được thiết kế để bảo đảm lời gọi đuôi đúng cách. Ví dụ, Scheme yêu cầu hỗ trợ proper tail recursion theo đặc tả ngôn ngữ. Ngược lại, Python không bảo đảm TCO; Java cũng không quy định tối ưu lời gọi đuôi như một bảo đảm của nền tảng. Với C hoặc C++, compiler có thể thực hiện tối ưu lời gọi đuôi trong một số trường hợp, nhưng mã nguồn không thể mặc định rằng tối ưu sẽ luôn xảy ra.

Vì vậy, nếu độ sâu đệ quy lớn và giới hạn bộ nhớ quan trọng, hãy dựa vào bảo đảm của ngôn ngữ hoặc xác minh mã máy/hành vi runtime của cấu hình triển khai cụ thể. Không nên suy ra TCO chỉ từ việc hàm có dạng `return f(...)`.

## 6. TCO giảm phần bộ nhớ nào?

TCO chủ yếu loại bỏ sự tăng trưởng của **call stack** do chuỗi lời gọi đuôi. Nó không tự động loại bỏ mọi bộ nhớ phụ của thuật toán.

| Thành phần bộ nhớ | Tác động của TCO |
|---|---|
| Stack frame của các lời gọi đuôi | Có thể được tái sử dụng, tránh tăng theo độ sâu |
| Tham số và biến cục bộ của frame hiện tại | Vẫn cần không gian cho trạng thái bước hiện tại |
| Accumulator | Vẫn tồn tại; có thể có kích thước tăng theo dữ liệu |
| Đối tượng được cấp phát trên heap | Không tự động được giải phóng hoặc loại bỏ bởi TCO |
| Đầu ra cần giữ lại | Vẫn cần bộ nhớ theo kích thước đầu ra |
| Dữ liệu đầu vào | Vẫn chiếm bộ nhớ theo cách biểu diễn của đầu vào |

Ví dụ, tính giai thừa với số nguyên độ chính xác tùy ý có accumulator ngày càng lớn. Số bit của `n!` là `Θ(n log n)`, nên dù TCO giữ stack ở mức `O(1)`, bộ nhớ để lưu accumulator vẫn tăng theo số bit của kết quả. Nếu dùng mô hình từ máy với số nguyên cố định và bỏ qua tràn số, accumulator có thể được xem là một từ có kích thước hằng số; đó là một giả định khác.

Do đó, cần nêu rõ đang phân tích **bộ nhớ ngăn xếp**, **bộ nhớ phụ tổng thể** hay **tổng bộ nhớ gồm cả đầu vào và đầu ra**. Phát biểu “đệ quy đuôi dùng `O(1)` bộ nhớ” thường chỉ chính xác khi đang nói về stack trong mô hình frame hằng số và có TCO.

## 7. Chuyển đệ quy đuôi thành vòng lặp

Đệ quy đuôi với accumulator thường có thể chuyển trực tiếp thành vòng lặp. Ví dụ:

```python
def factorial_iterative(n):
    acc = 1
    while n > 1:
        acc *= n
        n -= 1
    return acc
```

Phiên bản vòng lặp giữ trạng thái trong các biến cục bộ và không tạo frame mới cho từng bước. Với mô hình số nguyên có kích thước cố định, stack phụ là `O(1)`. Với số nguyên lớn, accumulator vẫn cần số bit tăng theo độ lớn của kết quả.

Vòng lặp là lựa chọn thực tế trong những ngôn ngữ không bảo đảm TCO, hoặc khi cần kiểm soát rõ bộ nhớ ngăn xếp. Tuy nhiên, việc chuyển đổi cần bảo toàn điều kiện dừng, thứ tự cập nhật trạng thái và bất biến của thuật toán.

## 8. Đệ quy đuôi và đệ quy tương hỗ

Không chỉ đệ quy tự gọi cùng một hàm mới có thể là đệ quy đuôi. Hai hàm có thể gọi nhau ở vị trí đuôi:

```text
is_even(n):
    nếu n == 0: trả về true
    trả về is_odd(n - 1)

is_odd(n):
    nếu n == 0: trả về false
    trả về is_even(n - 1)
```

Mỗi hàm trả trực tiếp kết quả của hàm kia. Nếu runtime hỗ trợ proper tail calls giữa các hàm, chuỗi gọi qua lại có thể dùng stack hằng số. Nếu runtime chỉ tối ưu một số trường hợp tự đệ quy, đệ quy tương hỗ vẫn có thể làm stack tăng.

Điều này cho thấy cần kiểm tra chính xác phạm vi bảo đảm của môi trường: tối ưu self-tail recursion, tail calls giữa các hàm hay proper tail recursion tổng quát.

## 9. So sánh chi phí của ba cách viết

Giả sử tính tổng `1 + 2 + ... + n`, với phép cộng và phép gán có chi phí hằng số:

| Cách cài đặt | Thời gian | Stack phụ | Ghi chú |
|---|---:|---:|---|
| Đệ quy thường | `Θ(n)` | `Θ(n)` | Mỗi frame còn phép cộng chờ |
| Đệ quy đuôi, không có TCO | `Θ(n)` | `Θ(n)` | Cấu trúc đuôi nhưng vẫn tạo frame |
| Đệ quy đuôi có TCO | `Θ(n)` | `Θ(1)` | Frame được tái sử dụng |
| Vòng lặp | `Θ(n)` | `Θ(1)` | Trạng thái được cập nhật tại chỗ |

TCO thay đổi mức sử dụng stack, không nhất thiết thay đổi số phép toán. Trong một số môi trường, tối ưu lời gọi đuôi còn giúp tránh lỗi tràn stack khi xử lý chuỗi thao tác dài. Tuy nhiên, nếu mỗi bước tạo dữ liệu heap mới hoặc accumulator tăng kích thước, tổng bộ nhớ vẫn có thể lớn.

## 10. Cách kiểm tra một hàm có thực sự giảm stack

Khi đánh giá một chương trình, có thể đi theo trình tự:

1. **Xác định độ sâu lời gọi tối đa.** Số bước đệ quy có tăng theo `n` hay theo một đại lượng khác?
2. **Kiểm tra vị trí đuôi.** Sau mỗi lời gọi có còn phép toán, xử lý kết quả hoặc dọn dẹp cần thực hiện không?
3. **Kiểm tra bảo đảm ngôn ngữ.** Tài liệu ngôn ngữ có yêu cầu proper tail calls hay chỉ cho phép compiler tối ưu tùy chọn?
4. **Kiểm tra cấu hình compiler/runtime.** Mức tối ưu, kiến trúc và các tính năng debug có ảnh hưởng đến TCO không?
5. **Đo đúng loại bộ nhớ.** Phân biệt stack, heap, dữ liệu đầu vào, accumulator và đầu ra.
6. **Thử đầu vào lớn có kiểm soát.** Quan sát mức stack hoặc giới hạn đệ quy; đo bộ nhớ trên nhiều kích thước để nhận ra xu hướng.

Một phép đo đơn lẻ không chứng minh được TCO cho mọi cấu hình. Nếu cần bảo đảm, ưu tiên đặc tả ngôn ngữ hoặc tài liệu compiler/runtime; nếu chỉ dựa trên một kết quả thực nghiệm, hãy ghi rõ phiên bản và cấu hình đã thử.

## 11. Những lỗi thường gặp

- **Cho rằng mọi lời gọi `return f(...)` đều được tối ưu:** đó chỉ là hình dạng vị trí đuôi; runtime còn phải hỗ trợ và áp dụng TCO.
- **Nhầm đệ quy đuôi với đệ quy thường:** `return n * f(n-1)` còn phép nhân chờ, nên không phải lời gọi đuôi.
- **Kết luận toàn bộ bộ nhớ là `O(1)`:** TCO chỉ loại bỏ tăng trưởng stack frame; accumulator, heap và đầu ra vẫn có thể tăng.
- **Giả định mọi ngôn ngữ đều tối ưu giống nhau:** Python không bảo đảm TCO, còn một số ngôn ngữ khác có bảo đảm hoặc cơ chế phụ thuộc compiler.
- **Chỉ kiểm tra một đường chạy:** mọi nhánh đệ quy cần được xem xét để biết lời gọi nào ở vị trí đuôi.
- **Bỏ qua chi phí số nguyên lớn:** accumulator của giai thừa tăng số bit dù stack có thể được giữ hằng số.
- **Nhầm cận khấu hao với TCO:** phân tích khấu hao chia sẻ chi phí trên chuỗi thao tác; TCO quản lý cách sử dụng stack của lời gọi đuôi. Đây là hai kỹ thuật khác nhau.

Đệ quy đuôi tạo cơ hội để runtime tái sử dụng khung gọi hàm, nhưng chỉ TCO thực sự mới làm độ sâu stack không tăng theo số lần gọi. Khi phân tích bộ nhớ, hãy kiểm tra cả vị trí lời gọi, bảo đảm của ngôn ngữ hoặc compiler và những dữ liệu khác vẫn được giữ trong quá trình tính toán.
