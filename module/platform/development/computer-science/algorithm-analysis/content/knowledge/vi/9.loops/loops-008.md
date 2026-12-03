# Vòng lặp có break, return và nhánh điều kiện

Không phải vòng lặp nào cũng chạy hết số lượt được ghi trong phần đầu của câu lệnh. Một nhánh `break` có thể kết thúc vòng lặp sớm; `return` có thể kết thúc cả hàm; còn câu lệnh điều kiện quyết định phần công việc nào thực sự được thực hiện ở mỗi lượt. Khi phân tích thời gian, ta phải đếm đường thực thi thực tế thay vì chỉ nhìn số vòng lặp tối đa trên cú pháp.

Ba cấu trúc này có vai trò khác nhau. `break` thoát khỏi vòng lặp gần nhất chứa nó; `return` kết thúc lời gọi hàm hiện tại và trả quyền điều khiển về nơi gọi; `if/else` chọn một nhánh trong các nhánh thay thế. Sự khác biệt đó đặc biệt quan trọng trong vòng lặp lồng nhau, tìm kiếm tuần tự, xử lý dữ liệu có điều kiện và các thuật toán có thể kết thúc ngay khi tìm thấy kết quả.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích vòng lặp cần kết hợp số lượt lặp, chi phí mỗi lượt và điều kiện dừng. Bài này trình bày phạm vi tác động của `break` và `return`, cách cộng chi phí các nhánh, cách tính số lượt thực tế trong vòng lặp đơn và lồng nhau, cùng cách phân biệt cận tốt nhất, xấu nhất và kỳ vọng.

## 1. Đường điều khiển quyết định công việc thực tế

Xét vòng lặp:

```python
for i in range(n):
    process(i)
```

Nếu `process(i)` có chi phí `Θ(1)`, vòng lặp chạy đúng `n` lượt và tổng thời gian là `Θ(n)`. Nhưng nếu có điều kiện dừng sớm:

```python
for i in range(n):
    if should_stop(i):
        break
    process(i)
```

số lượt có thể ít hơn `n`. Gọi `t` là số lượt thực sự bắt đầu kiểm tra điều kiện, bao gồm lượt phát hiện điều kiện dừng nếu có. Khi chi phí mỗi lượt là hằng số, thời gian là `Θ(t)`; `t` phụ thuộc vị trí điều kiện dừng hoặc việc điều kiện có bao giờ đúng hay không.

Vì thế, một mô hình chính xác hơn có thể viết `T(n,t)`, sau đó suy ra:

- Cận xấu nhất bằng cách tìm giá trị lớn nhất có thể của `t`.
- Cận tốt nhất bằng cách tìm giá trị nhỏ nhất có thể của `t`.
- Cận kỳ vọng bằng cách xác định phân phối của vị trí dừng hoặc dữ liệu đầu vào.

Không được tự động kết luận rằng có `break` thì thuật toán là `O(1)`. Nếu điều kiện chỉ đúng ở lượt cuối hoặc không bao giờ đúng, vòng lặp vẫn thực hiện `Θ(n)` lượt.

## 2. `break`: thoát khỏi vòng lặp gần nhất

Lệnh `break` kết thúc ngay vòng lặp gần nhất đang chứa nó. Sau đó, chương trình tiếp tục ở câu lệnh đầu tiên sau vòng lặp đó.

```python
for value in values:
    if value == target:
        break
    inspect(value)

use_result()
```

Khi tìm thấy `target`, vòng lặp dừng và chương trình tiếp tục với `use_result()`. Nếu không tìm thấy, vòng lặp chạy hết.

Với `n` phần tử, giả sử mỗi lần kiểm tra và xử lý tốn `Θ(1)`, gọi `t` là số phần tử đã kiểm tra. Ta có:

\[
T(n,t)=\Theta(t),\qquad 1\le t\le n
\]

(nếu đầu vào rỗng thì không có lượt kiểm tra). Do đó, cận xấu nhất là `Θ(n)`. Nếu phần tử cần tìm nằm ngay đầu dãy, thời gian là `Θ(1)`.

### `break` trong vòng lặp lồng nhau

Trong hầu hết ngôn ngữ lập trình phổ biến, `break` chỉ thoát vòng lặp gần nhất, không tự động thoát tất cả vòng lặp bên ngoài:

```python
for i in range(n):
    for j in range(n):
        if condition(i, j):
            break
        work(i, j)
    after_inner_loop(i)
```

Khi điều kiện đúng, vòng `j` kết thúc; vòng `i` vẫn tiếp tục với giá trị kế tiếp. Nếu ngôn ngữ có hỗ trợ `break` có nhãn hoặc cơ chế thoát nhiều tầng, phạm vi thoát phải được xác định theo cú pháp cụ thể.

Gọi `tᵢ` là số lượt vòng trong thực hiện ở lần lặp ngoài thứ `i`. Nếu chi phí mỗi lượt là hằng số, tổng thời gian có dạng:

\[
T(n)=\Theta\left(n+\sum_{i=0}^{n-1}t_i\right).
\]

Số hạng `n` tính chi phí điều khiển vòng ngoài và phần việc sau vòng trong. Chỉ biết mỗi vòng trong có `break` không đủ để suy ra tổng thời gian là tuyến tính; phải biết các giá trị `tᵢ`.

## 3. Ví dụ tính chi phí khi vòng trong có `break`

Xét:

```python
for i in range(n):
    for j in range(n):
        if j == i:
            break
        work(i, j)
```

Ở lần lặp ngoài có chỉ số `i`, vòng trong kiểm tra các giá trị `j=0,1,...,i`. Nó dừng tại `j=i`, nên có `i+1` lượt kiểm tra. Tổng số lượt là:

\[
\sum_{i=0}^{n-1}(i+1)
=1+2+\cdots+n
=\frac{n(n+1)}2
=\Theta(n^2).
\]

Vòng trong có dừng sớm ở mỗi lần lặp ngoài, nhưng tổng thời gian vẫn là `Θ(n²)` vì số lượt của nó tăng dần theo `i`.

So sánh với trường hợp điều kiện dừng ngay ở lượt đầu:

```python
for i in range(n):
    for j in range(n):
        if j == 0:
            break
        work(i, j)
```

Mỗi vòng trong chỉ kiểm tra một lần, nên tổng thời gian là `Θ(n)`. Hai đoạn mã có cùng số vòng lặp lồng nhau, nhưng tổng chi phí khác nhau do số lượt thực tế của vòng trong khác nhau.

## 4. `return`: kết thúc lời gọi hàm hiện tại

Khác với `break`, lệnh `return` kết thúc toàn bộ lời gọi hàm hiện tại, bất kể nó xuất hiện trong bao nhiêu vòng lặp hoặc nhánh điều kiện.

```python
def find_first(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1
```

Khi tìm thấy phần tử, hàm trả về ngay và không kiểm tra phần còn lại. Nếu không tìm thấy, hàm phải duyệt hết `n` phần tử.

Với chi phí kiểm tra hằng số:

- Tốt nhất: `Θ(1)` nếu phần tử đầu tiên khớp.
- Xấu nhất: `Θ(n)` nếu phần tử cuối cùng khớp hoặc không có phần tử khớp.
- Kỳ vọng: phụ thuộc phân phối vị trí phần tử cần tìm và xác suất không xuất hiện.

Nếu hàm được gọi bên trong một vòng lặp của hàm khác, `return` chỉ kết thúc hàm được gọi. Chương trình gọi tiếp tục từ câu lệnh sau lời gọi hàm:

```python
for query in queries:
    position = find_first(values, query)
    record(position)
```

Một lần `return` sớm trong `find_first` không làm kết thúc vòng lặp duyệt `queries`. Nếu có `q` truy vấn và mỗi truy vấn tốn `T_find(n)`, tổng thời gian có thể là `O(q·T_find(n))`, cộng chi phí ghi nhận kết quả.

Trong một số ngôn ngữ, khi `return` rời khỏi hàm, các khối dọn dẹp như `finally`, destructor hoặc cơ chế giải phóng tài nguyên vẫn có thể chạy. Khi phân tích thời gian thực tế, cần tính chi phí dọn dẹp nếu nó phụ thuộc kích thước dữ liệu; quy tắc cụ thể phụ thuộc ngôn ngữ và mô hình quản lý tài nguyên.

## 5. Nhánh điều kiện: chỉ cộng chi phí của đường được chọn

Với cấu trúc:

```python
if condition:
    branch_a()
else:
    branch_b()
```

hai nhánh là các lựa chọn thay thế. Trong một lần thực thi, chương trình đánh giá điều kiện rồi chạy một nhánh phù hợp; không chạy cả hai nhánh.

Gọi `C(n)` là chi phí kiểm tra điều kiện, `A(n)` là chi phí nhánh A và `B(n)` là chi phí nhánh B. Cận xấu nhất trên các đầu vào kích thước `n` là:

\[
T_{worst}(n)=O\big(C(n)+\max\{A(n),B(n)\}\big).
\]

Nếu chỉ có `if` không có `else`, có thể xem nhánh còn lại có chi phí thân bằng 0. Nếu cả hai nhánh đều có thể xảy ra và cần cận chặt, ta xét nhánh có chi phí lớn nhất có thể đạt.

Ví dụ:

```python
if n % 2 == 0:
    process_all(n)   # Θ(n)
else:
    process_one()   # Θ(1)
```

Với đầu vào chẵn, thân nhánh tốn `Θ(n)`; với đầu vào lẻ, thân nhánh tốn `Θ(1)`. Cận xấu nhất theo mọi đầu vào kích thước `n` là `Θ(n)`, nhưng phân tích theo lớp đầu vào cho ta hai kết quả khác nhau.

Nếu sau nhánh điều kiện còn có công việc chung `D(n)`, tổng chi phí là chi phí điều kiện cộng chi phí nhánh được chọn cộng `D(n)`. Ta không cộng `A(n)+B(n)` vì hai nhánh không chạy nối tiếp.

## 6. Nhánh điều kiện bên trong vòng lặp

Khi điều kiện được kiểm tra ở mỗi lượt, cần tính chi phí của nhánh được chọn tại từng lượt. Ví dụ:

```python
for i in range(n):
    if expensive_condition(i):
        process_large(i)   # Θ(n)
    else:
        process_small(i)   # Θ(1)
```

Gọi `q` là số lượt đi vào nhánh tốn `Θ(n)`. Nếu điều kiện kiểm tra tốn `Θ(1)`, tổng thời gian là:

\[
T(n,q)=\Theta\big(n + qn\big),
\qquad 0\le q\le n.
\]

Nếu `q=0`, thời gian là `Θ(n)`; nếu `q=Θ(n)`, thời gian là `Θ(n²)`. Cận xấu nhất là `Θ(n²)` khi nhánh đắt có thể xảy ra ở mọi lượt.

Đối với nhánh `if/elif/else`, các điều kiện được kiểm tra theo thứ tự cho đến khi một điều kiện đúng hoặc đến nhánh `else`. Chi phí đánh giá điều kiện có thể khác nhau; phải cộng các điều kiện thực sự được kiểm tra trên đường đi đó. Không nên chỉ tính thân nhánh mà bỏ qua một phép kiểm tra có thể tốn `Θ(n)`.

## 7. Kết hợp nhánh điều kiện, `break` và `return`

Các cấu trúc có thể lồng nhau. Xét thuật toán tìm kiếm trong danh sách các nhóm:

```python
def find_in_groups(groups, target):
    # Giả sử từng group đã được sắp xếp tăng dần.
    for group in groups:
        if not group:
            continue

        for item in group:
            if item == target:
                return item
            if item > target:
                break

    return None
```

Để phân tích đoạn mã, cần theo dõi riêng từng hành động:

- `continue` bỏ phần còn lại của lượt hiện tại ở vòng trong và chuyển sang phần tử tiếp theo.
- `break` dừng vòng trong đang duyệt `item`, rồi vòng ngoài tiếp tục nhóm tiếp theo.
- `return` kết thúc toàn bộ hàm `find_in_groups` ngay khi tìm thấy `target`.
- Các nhánh `if` quyết định điều kiện nào được kiểm tra tiếp và thân lệnh nào được chạy.

Gọi `N` là tổng số phần tử của mọi nhóm. Nếu mỗi phần tử chỉ được xét tối đa một lần trước khi gặp `break` hoặc `return`, thời gian xấu nhất là `O(N+g)`, với `g` là số nhóm cần kiểm tra (chi phí duyệt các nhóm, kể cả nhóm rỗng). Nếu không tìm thấy mục tiêu và không có `break` sớm, mọi phần tử có thể được xét, nên cận này đạt được khi mỗi phép kiểm tra tốn hằng số.

Ví dụ cho thấy phải xác định phạm vi tác động của từng lệnh điều khiển trước khi cộng số phép toán. `break` trong vòng trong không bỏ qua các nhóm còn lại; chỉ `return` mới kết thúc hàm.

## 8. Best-case, worst-case và expected-case khi có dừng sớm

Một thuật toán có `break` hoặc `return` thường có thời gian phụ thuộc vị trí mà điều kiện được kích hoạt. Ba loại phân tích trả lời các câu hỏi khác nhau:

| Loại phân tích | Cách chọn đầu vào hoặc đường thực thi | Ví dụ tìm kiếm tuyến tính |
|---|---|---|
| Tốt nhất (best-case) | Đầu vào làm thuật toán kết thúc sớm nhất | Phần tử ở vị trí đầu: `Θ(1)` |
| Xấu nhất (worst-case) | Đầu vào buộc thuật toán làm nhiều việc nhất | Phần tử cuối hoặc không có: `Θ(n)` |
| Kỳ vọng (expected-case) | Lấy trung bình có trọng số theo phân phối đã nêu | Nếu vị trí xuất hiện đều trong `n` vị trí, số kiểm tra kỳ vọng là `(n+1)/2 = Θ(n)` |

Để tính kỳ vọng, cần nêu mô hình xác suất. Nếu vị trí phần tử khớp là `J`, số lần kiểm tra là `J`; khi `J` phân bố đều trên `1..n`:

\[
\mathbb{E}[J]=\frac{1}{n}\sum_{j=1}^{n}j
=\frac{n+1}{2}=\Theta(n).
\]

Nếu có xác suất `p` phần tử không xuất hiện, trường hợp đó tốn `n` phép kiểm tra và phải được đưa vào kỳ vọng. Không thể gọi một thuật toán là “trung bình nhanh” chỉ vì nó có thể dừng sớm; kết luận phụ thuộc phân phối đầu vào.

## 9. Chứng minh tính dừng khi có `break` và nhánh điều kiện

Trong vòng lặp có nhiều nhánh, cần chứng minh mọi đường thực thi đều kết thúc. Có hai cách kết thúc phổ biến:

1. Một nhánh đạt điều kiện `break` hoặc `return`.
2. Vòng lặp tiếp tục nhưng biến đo giảm cho đến khi điều kiện vòng lặp sai.

Không đủ nếu chỉ chứng minh một nhánh dừng. Ví dụ:

```python
while n > 0:
    if n % 2 == 0:
        break
    n += 2
```

Nếu `n` dương lẻ, nhánh không `break` làm `n` tăng thêm 2 và vẫn lẻ; vòng lặp có thể chạy mãi. Muốn chứng minh dừng, phải kiểm tra cả nhánh có `break` lẫn nhánh không `break`.

Một biến thể (loop variant) thường dùng là số nguyên không âm giảm nghiêm ngặt ở mọi lượt không kết thúc. Nếu có một nhánh `return`, nhánh đó kết thúc hàm; các nhánh còn lại vẫn cần có lập luận dừng riêng. Điều kiện `break` chỉ chứng minh vòng lặp gần nhất kết thúc trên đường đi kích hoạt nó.

## 10. Những nhầm lẫn thường gặp

**Cho rằng `break` thoát tất cả vòng lặp.** Trong cách dùng thông thường, nó chỉ thoát vòng lặp gần nhất. Vòng ngoài vẫn tiếp tục.

**Đồng nhất `break` với `return`.** `break` chuyển điều khiển ra sau vòng lặp; `return` kết thúc lời gọi hàm hiện tại.

**Cộng chi phí của cả hai nhánh `if/else`.** Hai nhánh thay thế nhau. Cận xấu nhất xét nhánh đắt nhất có thể xảy ra, cộng chi phí điều kiện.

**Cho rằng có `break` thì vòng lặp là hằng số.** Điều kiện có thể chỉ đúng sau `n` lượt hoặc không đúng lần nào.

**Cho rằng `break` trong vòng trong làm vòng ngoài dừng.** Phải tính số lượt của vòng ngoài riêng, trừ khi có thêm lệnh thoát phù hợp.

**Bỏ chi phí kiểm tra điều kiện.** Điều kiện có thể chứa tìm kiếm, phép duyệt hoặc lời gọi hàm tốn thời gian.

**Nhầm best-case với expected-case.** Một đường thực thi tốt nhất không đại diện cho trung bình; expected-case cần phân phối xác suất rõ ràng.

**Chỉ chứng minh nhánh dừng sớm.** Các nhánh không kích hoạt `break` hoặc `return` vẫn phải kết thúc.

## 11. Quy trình phân tích vòng lặp có nhánh

Khi phân tích mã có `break`, `return` hoặc nhiều nhánh điều kiện, hãy làm theo thứ tự:

1. **Xác định phạm vi điều khiển:** lệnh `break` thoát vòng nào; `return` kết thúc hàm nào; `continue` bỏ qua phần nào.
2. **Liệt kê các đường thực thi:** điều kiện nào được kiểm tra, nhánh nào có thể chạy, và đường nào kết thúc sớm.
3. **Đếm lượt thực tế:** với mỗi vòng lặp, xác định số lượt trước khi điều kiện dừng được kích hoạt; với vòng lồng nhau, đặt `tᵢ` cho từng lần lặp ngoài.
4. **Tính chi phí mỗi lượt:** bao gồm điều kiện, thân nhánh được chọn, cập nhật biến và phần dọn dẹp có liên quan.
5. **Cộng đúng các phần:** cộng các câu lệnh tuần tự; với nhánh thay thế, dùng chi phí của nhánh được chọn; với vòng lặp, cộng qua các lượt thực tế.
6. **Xét các loại cận:** tìm trường hợp tốt nhất và xấu nhất; chỉ tính kỳ vọng khi có phân phối xác suất cụ thể.
7. **Chứng minh tính dừng:** kiểm tra mọi nhánh không thoát sớm bằng `break` hoặc `return` và xác định biến thể nếu cần.
8. **Kiểm tra bằng đầu vào biên:** điều kiện đúng ngay đầu, đúng ở cuối, không bao giờ đúng, vòng trong rỗng và các nhánh có chi phí khác nhau.

Phân tích đúng vòng lặp có nhánh là phân tích đúng số lệnh thực sự được thực hiện trên từng đường điều khiển. `break` thay đổi số lượt của vòng lặp gần nhất; `return` kết thúc lời gọi hàm; nhánh điều kiện chọn một phần công việc. Khi xác định đúng phạm vi và số lượt, ta có thể đưa ra cận thời gian phù hợp với từng loại đầu vào thay vì suy luận chỉ từ hình thức của mã nguồn.
