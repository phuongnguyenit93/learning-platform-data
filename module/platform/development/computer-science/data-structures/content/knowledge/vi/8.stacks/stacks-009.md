# Ngăn xếp đơn điệu và bất biến thứ tự

Cho dãy nhiệt độ từng ngày, câu hỏi “phải chờ bao nhiêu ngày để gặp một ngày nóng hơn?” có thể giải bằng cách lần lượt dò về sau cho từng ngày. Tuy nhiên, cách làm trực tiếp có thể so sánh gần `n²` cặp phần tử. **Ngăn xếp đơn điệu** (*monotonic stack*) tận dụng một bất biến về thứ tự để tìm các phần tử gần nhất lớn hơn hoặc nhỏ hơn trong **`O(n)` thời gian**, dù một vòng lặp có thể chứa nhiều lần `pop`.

Đây là bài học trong chương **Ngăn xếp** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Trong bài này, điểm mấu chốt không phải thuộc lòng một đoạn mã có vòng `while`, mà là biết **vì sao ngăn xếp được duy trì theo thứ tự**, khi nào phần tử có thể bị loại và kết quả nào được bảo đảm.

Sau bài học, bạn có thể:

- Phân biệt stack LIFO thông thường với stack có **bất biến đơn điệu**.
- Chọn đúng ngăn xếp tăng/giảm và toán tử so sánh `<`, `<=`, `>`, `>=` cho từng yêu cầu.
- Chứng minh tính đúng của thuật toán tìm phần tử **lớn hơn/nhỏ hơn gần nhất** ở bên trái hoặc bên phải.
- Giải thích bằng **phân tích khấu hao** vì sao tổng số lần `push` và `pop` là `O(n)`.
- Viết thuật toán Python cho *next greater element*, *previous smaller element*, nhiệt độ ngày tiếp theo và diện tích hình chữ nhật lớn nhất trong histogram.
- Xử lý phần tử bằng nhau, mảng rỗng, phần tử không có đáp án và các giới hạn về bộ nhớ, thứ tự dữ liệu.

## 1. Nhắc lại stack và ý tưởng “đơn điệu”

**Stack** (*ngăn xếp*) là kiểu dữ liệu LIFO (*last in, first out*): phần tử vào sau được lấy ra trước. Các phép cơ bản gồm:

- `push(x)`: thêm `x` lên đỉnh.
- `pop()`: loại và lấy phần tử ở đỉnh.
- `top()/peek()`: đọc đỉnh mà không xóa.
- `empty()`: kiểm tra rỗng.

Một stack thông thường **không áp đặt thứ tự** cho các giá trị. Một **stack đơn điệu** dùng các phép `pop` có điều kiện để luôn giữ các giá trị theo một quan hệ thứ tự nhất định từ **đáy** đến **đỉnh**.

| Loại bất biến | Dãy giá trị nhìn từ đáy đến đỉnh | Điều kiện |
| --- | --- | --- |
| **Không giảm** (*non-decreasing*) | `[1,2,2,5]` | `s[0] <= s[1] <= ...` |
| **Tăng nghiêm ngặt** (*strictly increasing*) | `[1,2,5]` | `s[0] < s[1] < ...` |
| **Không tăng** (*non-increasing*) | `[7,5,5,2]` | `s[0] >= s[1] >= ...` |
| **Giảm nghiêm ngặt** (*strictly decreasing*) | `[7,5,2]` | `s[0] > s[1] > ...` |

Tên gọi “stack tăng” hoặc “stack giảm” đôi khi được dùng cho cả biến thể nghiêm ngặt và không nghiêm ngặt. **Không được suy ra cách xử lý các giá trị bằng nhau chỉ từ tên gọi**; hãy viết cụ thể bất biến và điều kiện `pop`.

### 1.1. Vì sao có thể xóa khỏi stack?

Stack không nhất thiết chứa tất cả phần tử đã đọc. Nó giữ những **ứng viên còn hữu ích** cho câu hỏi ta đang giải.

Ví dụ, khi tìm phần tử lớn hơn gần nhất ở bên phải, ta quét dãy từ trái sang phải. Một phần tử chưa tìm được phần tử lớn hơn sẽ được giữ lại. Khi gặp giá trị hiện tại lớn hơn nó, ta có thể hoàn tất kết quả của phần tử ấy rồi `pop`. Do đang quét theo thứ tự, không có phần tử nào nằm giữa hai vị trí mà ta bỏ qua chưa xét.

**Bất biến đơn điệu là hệ quả của quy tắc loại ứng viên**, không phải vì đầu vào đã được sắp xếp. Mảng đầu vào có thể hoàn toàn hỗn độn; ta vẫn duy trì được một stack các ứng viên có thứ tự.

### 1.2. Nên lưu giá trị hay chỉ số?

Thường nên lưu **chỉ số** `i` thay vì chỉ lưu `A[i]`:

- Biết cả giá trị `A[i]` lẫn vị trí của phần tử.
- Tính được khoảng cách, chẳng hạn `i - j` ngày hoặc vị trí tiếp theo.
- Phân biệt được những phần tử **cùng giá trị** nhưng ở các vị trí khác nhau.
- Đánh dấu đáp án cho đúng chỉ số chưa được giải quyết.

Ví dụ, hai số `5` ở vị trí `2` và `7` có thể có phần tử lớn hơn tiếp theo khác nhau. Nếu chỉ lưu số `5`, rất khó phân biệt hai yêu cầu đó.

Trong mã phía dưới, `stack` chứa **chỉ số tăng dần từ đáy đến đỉnh** vì ta quét từ trái sang phải. Bất biến đơn điệu áp dụng cho các **giá trị tại chỉ số ấy**, không phải cho bản thân số chỉ số.

## 2. Bài toán cơ sở: phần tử lớn hơn gần nhất ở bên phải

Cho mảng `A[0..n-1]`. Với mỗi `i`, tìm chỉ số nhỏ nhất `j` sao cho:

```text
j > i  và  A[j] > A[i]
```

Nếu không tồn tại, trả `-1`. Bài toán thường gọi *next greater element* (**NGE**); chữ “greater” trong đặc tả ở đây nghĩa là **lớn hơn nghiêm ngặt**, không phải lớn hơn hoặc bằng.

Ví dụ:

```text
Chỉ số:           0   1   2   3   4
A:               [2,  1,  2,  4,  3]

Next greater idx: [3,  2,  3, -1, -1]
Next greater val: [4,  2,  4,  —,  —]
```

Lưu ý phần tử `2` ở chỉ số `0` **không được** chọn phần tử `2` ở chỉ số `2` làm đáp án, vì hai giá trị bằng nhau. Phần tử lớn hơn gần nhất của `A[0]` là `4` ở vị trí `3`.

### 2.1. Tư duy trực tiếp và vấn đề chi phí

Cách đơn giản là, với mỗi `i`, thử `j=i+1,i+2,...` đến khi gặp `A[j]>A[i]`.

```python
def next_greater_bruteforce(a: list[int]) -> list[int]:
    n = len(a)
    result = [-1] * n
    for i in range(n):
        for j in range(i + 1, n):
            if a[j] > a[i]:
                result[i] = j
                break
    return result
```

Trong trường hợp dãy giảm `[5,4,3,2,1]`, nhiều phần tử phải duyệt hết phần đuôi. Tổng so sánh đạt `Θ(n²)`. Cần một cách **chia sẻ công việc tìm kiếm giữa các vị trí** thay vì dò đi dò lại từng cặp.

## 3. Xây dựng stack giảm theo giá trị

Ta quét `i` từ trái sang phải. Stack giữ các chỉ số **chưa có đáp án**, sao cho các giá trị `A[index]` từ đáy đến đỉnh **không tăng**.

**Quy tắc xử lý phần tử `A[i]`:**

1. Trong khi stack không rỗng và `A[stack[-1]] < A[i]`, phần tử ở đỉnh vừa gặp phần tử lớn hơn đầu tiên: gán đáp án của nó bằng `i` rồi `pop`.
2. Sau khi không còn phần tử đỉnh nhỏ hơn `A[i]`, `push(i)`.
3. Khi quét hết mảng, mọi chỉ số còn trong stack không có phần tử lớn hơn ở bên phải nên giữ đáp án `-1`.

### 3.1. Minh họa từng bước

Với `A=[2,1,2,4,3]`, stack bên dưới được biểu diễn bằng **giá trị@chỉ_số**, từ đáy sang đỉnh:

| Đọc phần tử | Đỉnh bị pop | Đáp án vừa xác định | Stack sau bước |
| --- | --- | --- | --- |
| `2@0` | Không | Chưa có | `[2@0]` |
| `1@1` | Không | Chưa có | `[2@0,1@1]` |
| `2@2` | `1@1` | `answer[1]=2` | `[2@0,2@2]` |
| `4@3` | `2@2`, rồi `2@0` | `answer[2]=3`, `answer[0]=3` | `[4@3]` |
| `3@4` | Không | Chưa có | `[4@3,3@4]` |
| Kết thúc | — | `answer[3]=answer[4]=-1` | — |

Tại bước `i=2`, hai phần tử `2` bằng nhau nên `2@0` **không bị pop**: ta dùng phép `<`, không dùng `<=`. Tại bước `i=3`, `4` lớn hơn cả hai phần tử `2` nên chúng được giải quyết ngay.

### 3.2. Cài đặt Python

```python
def next_greater_indices(a: list[int]) -> list[int]:
    """Chỉ số phần tử > A[i] gần nhất về bên phải; -1 nếu không có."""
    result = [-1] * len(a)
    stack: list[int] = []  # Chỉ số chưa có đáp án; giá trị không tăng.

    for i, value in enumerate(a):
        while stack and a[stack[-1]] < value:
            j = stack.pop()
            result[j] = i
        stack.append(i)

    return result


data = [2, 1, 2, 4, 3]
indices = next_greater_indices(data)
assert indices == [3, 2, 3, -1, -1]
assert [data[j] if j != -1 else None for j in indices] == [
    4, 2, 4, None, None
]
assert next_greater_indices([]) == []
assert next_greater_indices([5, 5, 5]) == [-1, -1, -1]
```

**Đặc tả đầu ra:** hàm trả **chỉ số** thay vì giá trị. Trả `-1` là một quy ước sentinel; nếu số `-1` được phép có trong dữ liệu, trả chỉ số vẫn không nhập nhằng vì chỉ số hợp lệ luôn không âm.

## 4. Bất biến thứ tự và chứng minh tính đúng

Không nên chỉ nhớ “gặp giá trị lớn thì pop”. Phải giải thích vì sao hành động ấy luôn tìm được phần tử **gần nhất**.

### 4.1. Bất biến sau khi xử lý tiền tố

Sau khi xử lý xong `A[0..i-1]`, stack chứa các chỉ số `j < i` mà **chưa có phần tử lớn hơn nghiêm ngặt trong khoảng `(j,i)`**. Các chỉ số trong stack tăng dần từ đáy đến đỉnh, và giá trị tại chúng **không tăng**:

```text
Chỉ số trong stack: j0 < j1 < ... < jt
Giá trị tương ứng: A[j0] >= A[j1] >= ... >= A[jt]
```

Bất biến có hai phần độc lập:

1. **Tính chưa được giải quyết:** phần tử đang nằm trong stack vẫn chưa có đáp án ở tiền tố đã duyệt.
2. **Trật tự đơn điệu:** các giá trị từ đáy đến đỉnh không tăng.

Nếu chỉ giữ trật tự mà quên ý nghĩa “ứng viên chưa giải quyết”, ta không đủ cơ sở chứng minh phần tử được tìm là gần nhất.

### 4.2. Khởi tạo

Trước khi đọc phần tử đầu tiên, stack rỗng. Không có ứng viên nào bị bỏ qua, và quan hệ đơn điệu đúng một cách hiển nhiên.

### 4.3. Duy trì khi gặp `A[i]`

Nếu `A[i]` lớn hơn giá trị của đỉnh `j`, ta có:

- `i > j`, vì quét từ trái sang phải.
- `A[i] > A[j]`, đúng điều kiện tìm.
- Từ lúc `j` được đưa vào stack đến trước thời điểm `i`, `j` chưa bị pop. Nếu đã có một phần tử lớn hơn `A[j]` ở giữa, `j` phải bị pop ngay khi phần tử ấy được xử lý. Vậy **không có vị trí nhỏ hơn `i` nhưng lớn hơn `j` thỏa điều kiện**.

Do đó, `i` chính là chỉ số phần tử lớn hơn **đầu tiên** ở bên phải `j`. Gán `result[j]=i` là đúng.

Ta tiếp tục pop trong khi giá trị đỉnh nhỏ hơn `A[i]`. Khi vòng `while` dừng, hoặc stack rỗng, hoặc giá trị đỉnh `>= A[i]`. Push `i` lúc này giữ nguyên bất biến không tăng từ đáy đến đỉnh.

### 4.4. Kết thúc

Sau khi xét toàn bộ mảng, mỗi chỉ số còn trong stack chưa từng thấy phần tử lớn hơn ở phía sau. Không tồn tại đáp án cho nó; `-1` là đúng.

**Kết luận:** thuật toán trả chỉ số phần tử lớn hơn nghiêm ngặt gần nhất ở bên phải của từng phần tử, kể cả khi có giá trị trùng.

## 5. Tại sao tổng thời gian vẫn là `O(n)`?

Đoạn mã có vòng `for` bao ngoài vòng `while`. Nhìn hình thức, người mới học dễ kết luận chi phí là `O(n²)`. Nhưng ở đây **không có chuyện mỗi chỉ số bị pop nhiều lần**.

- Mỗi chỉ số từ `0` đến `n-1` được **push đúng một lần**.
- Khi một chỉ số bị pop, nó rời stack vĩnh viễn và **không bao giờ được push lần thứ hai**.
- Vì vậy, trong toàn bộ chương trình có tối đa `n` lần push và `n` lần pop.
- Các phép so sánh thất bại kết thúc vòng `while` cũng xảy ra tối đa một số lần tuyến tính theo số vòng `for`; thao tác đơn giản còn lại là hằng số.

Do đó tổng thời gian là **`O(n)`**, dù một lần xử lý phần tử có thể pop tới `Θ(n)` chỉ số.

### 5.1. Phân tích khấu hao bằng thế năng

Đặt **thế năng** `Φ` bằng số phần tử hiện có trong stack. Xét thao tác xử lý một giá trị mới; nếu có `k` lần pop rồi một lần push:

```text
Chi phí thực tế:         O(k + 1)
Thay đổi thế năng:       ΔΦ = 1 - k
Chi phí khấu hao:        O(k + 1) + (1 - k) = O(1)
```

Viết ở dạng đơn vị công việc tối giản, nếu một lần pop và một lần push đều được tính một đơn vị, `actual = k+1` và `amortized = actual + ΔΦ = 2`. Với `n` phần tử, tổng chi phí khấu hao `O(n)`, vì thế chi phí thực tế cũng là `O(n)`.

**Lưu ý:** `O(1)` **khấu hao mỗi lượt** không có nghĩa mọi lượt đều làm số bước hằng số. Chẳng hạn với dãy `[5,4,3,2,1,6]`, khi đọc `6` ở cuối, vòng `while` pop liên tiếp cả năm chỉ số trước đó; nhưng mỗi chỉ số vẫn chỉ bị pop tối đa một lần trong toàn bộ vòng duyệt.

### 5.2. Bộ nhớ

- Stack chứa tối đa `n` chỉ số, nên bộ nhớ phụ cho stack là `O(n)`.
- Mảng kết quả cũng dài `n`: `O(n)` bộ nhớ đầu ra.
- Chỉ vài biến vòng lặp cần `O(1)` thêm.

Không nên mô tả thuật toán này là `O(1)` bộ nhớ chỉ vì từng thao tác `push/pop` của stack là hằng số. Trên dãy không tăng, không có phần tử nào bị pop trước khi quét xong, nên stack có thể giữ cả `n` chỉ số.

## 6. Chọn tăng hay giảm? Chọn dấu so sánh nào?

Để tìm phần tử gần nhất bên phải, có thể **quét từ trái sang phải, giải đáp cho các chỉ số bị pop**. Tùy câu hỏi, quan hệ pop khác nhau:

| Đáp án cần tìm bên phải | Điều kiện pop khi gặp `x=A[i]` | Bất biến giá trị từ đáy đến đỉnh |
| --- | --- | --- |
| **Lớn hơn** nghiêm ngặt (`>`) | `A[stack[-1]] < x` | Không tăng (`>=`) |
| **Lớn hơn hoặc bằng** (`>=`) | `A[stack[-1]] <= x` | Giảm nghiêm ngặt (`>`) |
| **Nhỏ hơn** nghiêm ngặt (`<`) | `A[stack[-1]] > x` | Không giảm (`<=`) |
| **Nhỏ hơn hoặc bằng** (`<=`) | `A[stack[-1]] >= x` | Tăng nghiêm ngặt (`<`) |

Mỗi lần pop, gán vị trí hiện tại `i` làm đáp án cho chỉ số vừa pop. Chỉ số còn lại sau khi duyệt hết nhận `-1`.

**Giá trị trùng rất quan trọng.** Với `A=[3,3,5]`:

- *Next strictly greater* của `A[0]` là vị trí `2`, không phải `1`.
- *Next greater or equal* của `A[0]` là vị trí `1`.

Chỉ khác một dấu bằng trong vòng `while` nhưng ngữ nghĩa bài toán đã thay đổi.

### 6.1. Tìm phần tử gần nhất ở bên trái

Khi cần phần tử gần nhất **bên trái**, ta cũng quét trái sang phải nhưng dùng stack theo cách khác:

1. Pop các phần tử ở đỉnh **không thể là đáp án** cho giá trị hiện tại.
2. Đỉnh còn lại (nếu có) là vị trí gần nhất thỏa điều kiện.
3. Gán đáp án cho **phần tử hiện tại**, rồi push chỉ số hiện tại.

Ví dụ: để tìm phần tử **nhỏ hơn nghiêm ngặt gần nhất ở bên trái** (*previous strictly smaller*), pop mọi đỉnh có giá trị `>= A[i]`. Stack còn lại tăng nghiêm ngặt theo giá trị.

```python
def previous_smaller_indices(a: list[int]) -> list[int]:
    """Chỉ số A[j] < A[i] gần nhất với j < i; -1 nếu không có."""
    result = [-1] * len(a)
    stack: list[int] = []  # Giá trị tại chỉ số tăng nghiêm ngặt.

    for i, value in enumerate(a):
        while stack and a[stack[-1]] >= value:
            stack.pop()
        if stack:
            result[i] = stack[-1]
        stack.append(i)

    return result


assert previous_smaller_indices([4, 2, 2, 5, 1]) == [
    -1, -1, -1, 2, -1
]
assert previous_smaller_indices([1, 2, 3]) == [-1, 0, 1]
assert previous_smaller_indices([]) == []
```

Ở `A=[4,2,2,5,1]`, vị trí `3` có giá trị `5`, phần tử nhỏ hơn gần nhất bên trái là `2` ở chỉ số `2`. Hai giá trị `2` liên tiếp không làm lẫn “nhỏ hơn nghiêm ngặt” với “nhỏ hơn hoặc bằng”.

### 6.2. Bảng nhớ nhanh cho các câu hỏi bên trái

| Cần tìm bên trái | Pop các đỉnh có giá trị | Đỉnh còn lại là |
| --- | --- | --- |
| Lớn hơn nghiêm ngặt (`>`) | `<= A[i]` | Phần tử gần nhất `> A[i]` |
| Lớn hơn hoặc bằng (`>=`) | `< A[i]` | Phần tử gần nhất `>= A[i]` |
| Nhỏ hơn nghiêm ngặt (`<`) | `>= A[i]` | Phần tử gần nhất `< A[i]` |
| Nhỏ hơn hoặc bằng (`<=`) | `> A[i]` | Phần tử gần nhất `<= A[i]` |

Trong cách này, đỉnh sau khi pop mới là đáp án cho `i`; không gán `i` làm đáp án cho các chỉ số bị pop như trong bài toán *next greater*. Đây là **hai khuôn mẫu gần nhau nhưng khác thời điểm trả lời**.

### 6.3. Quét từ phải sang trái

Cũng có thể giải “phần tử tiếp theo bên phải” bằng cách quét từ **phải sang trái** và hỏi đỉnh stack còn lại. Ví dụ tìm phần tử **nhỏ hơn nghiêm ngặt đầu tiên bên phải**:

```python
def next_smaller_from_right(a: list[int]) -> list[int]:
    result = [-1] * len(a)
    stack: list[int] = []

    for i in range(len(a) - 1, -1, -1):
        while stack and a[stack[-1]] >= a[i]:
            stack.pop()
        if stack:
            result[i] = stack[-1]
        stack.append(i)

    return result


assert next_smaller_from_right([4, 2, 2, 5, 1]) == [
    1, 4, 4, 4, -1
]
```

Hai hướng quét đều có thể đạt `O(n)`, nhưng **bất biến và ý nghĩa của thao tác pop** phải được thiết lập theo hướng quét cụ thể. Không sao chép máy móc điều kiện pop từ một thuật toán sang hướng ngược mà bỏ qua chứng minh.

## 7. Ứng dụng 1: số ngày chờ nhiệt độ cao hơn

Với mảng `temperatures`, mỗi vị trí `i` cần số ngày phải đợi đến vị trí `j>i` đầu tiên có `temperatures[j] > temperatures[i]`. Nếu không có ngày nào như vậy, trả `0`.

Ví dụ:

```text
Nhiệt độ:       [73, 74, 75, 71, 69, 72, 76, 73]
Số ngày đợi:    [ 1,  1,  4,  2,  1,  1,  0,  0]
```

Ta dùng đúng thuật toán NGE ở mục 3, chỉ thay đầu ra từ **chỉ số** sang **khoảng cách** `i-j`.

```python
def daily_temperatures(temperatures: list[int]) -> list[int]:
    wait = [0] * len(temperatures)
    stack: list[int] = []  # Chỉ số chưa có ngày nóng hơn.

    for i, current in enumerate(temperatures):
        while stack and temperatures[stack[-1]] < current:
            previous_day = stack.pop()
            wait[previous_day] = i - previous_day
        stack.append(i)

    return wait


assert daily_temperatures([73, 74, 75, 71, 69, 72, 76, 73]) == [
    1, 1, 4, 2, 1, 1, 0, 0
]
assert daily_temperatures([70, 70, 70]) == [0, 0, 0]
assert daily_temperatures([]) == []
```

Vì dùng so sánh `<`, một ngày **nóng bằng** không được xem là đáp án. Mỗi chỉ số được push/pop tối đa một lần, nên thời gian `O(n)` và bộ nhớ phụ `O(n)`.

### 7.1. Liên hệ với bài toán Stock Span

*Stock span* hỏi số ngày liên tiếp tính lùi từ ngày `i` mà giá cổ phiếu **không lớn hơn** giá hiện tại. Để tìm ranh giới bên trái, ta pop các ngày có giá `<= price[i]`; đỉnh còn lại là **ngày gần nhất có giá lớn hơn nghiêm ngặt**. Khi đó:

```text
span[i] = i - previous_strictly_greater_index
Nếu không có ngày lớn hơn trước đó: previous_index = -1
```

```python
def stock_span(prices: list[int]) -> list[int]:
    result: list[int] = []
    stack: list[int] = []  # Giá tại chỉ số giảm nghiêm ngặt.

    for i, price in enumerate(prices):
        while stack and prices[stack[-1]] <= price:
            stack.pop()
        previous_greater = stack[-1] if stack else -1
        result.append(i - previous_greater)
        stack.append(i)

    return result


assert stock_span([100, 80, 60, 70, 60, 75, 85]) == [
    1, 1, 1, 2, 1, 4, 6
]
assert stock_span([5, 5, 5]) == [1, 2, 3]
```

Trường hợp giá bằng nhau cho thấy một lần nữa dấu `<=` là chủ ý: những ngày bằng giá hiện tại **được tính vào span**, nên chúng phải bị pop khi tìm ranh giới giá lớn hơn.

## 8. Ứng dụng 2: diện tích hình chữ nhật lớn nhất trong histogram

Một histogram gồm các cột có bề rộng bằng `1` và chiều cao không âm `heights[i]`. Ta cần diện tích lớn nhất của hình chữ nhật liên tiếp nằm dưới các cột.

Ví dụ:

```text
Chỉ số:    0  1  2  3  4  5
Chiều cao: 2  1  5  6  2  3
                    ┌─┐
                ┌─┐ │ │
                │ │ │ │
        ┌─┐     │ │ │ │ ┌─┐
        │ │ ┌─┐ │ │ │ │ │ │
        └─┴─┴─┴─┴─┴─┴─┴─┴─┴─┘

Hình chữ nhật cao 5, rộng 2 (cột 2 và 3) có diện tích 10.
```

Ý tưởng: mỗi cột `j` có chiều cao `h=heights[j]`. Hãy tìm đoạn rộng nhất chứa `j` mà mọi cột đều cao **ít nhất `h`**. Hai biên bị chặn bởi các cột **thấp hơn nghiêm ngặt** `h`.

### 8.1. Stack tăng và thời điểm biết biên phải

Ta duy trì stack các chỉ số có chiều cao **không giảm**. Khi gặp cột hiện tại thấp hơn chiều cao của đỉnh, cột đỉnh `j` không thể mở rộng sang phải qua vị trí hiện tại `i`; vì thế `i` là **biên phải đầu tiên có chiều cao nhỏ hơn** `heights[j]` trong quá trình quét.

Sau khi pop `j`:

- `height = heights[j]`.
- `right = i` là chỉ số của cột thấp hơn đang xét.
- `left = stack[-1]` nếu còn đỉnh, hoặc `-1` nếu stack rỗng.
- Chiều rộng sử dụng được là `right - left - 1`.
- Diện tích ứng viên là `height * (right - left - 1)`.

Với những cột bằng chiều cao, việc dùng điều kiện pop nghiêm ngặt `>` có thể khiến đỉnh còn lại bằng `height` (không phải luôn là một cột thấp hơn nghiêm ngặt). Khi đó đoạn tính cho một cột có thể chưa phải đoạn **rộng tối đa** của chính chiều cao ấy; tuy nhiên một cột bằng chiều cao được pop sau sẽ bao phủ toàn bộ đoạn đó, nên giá trị **diện tích lớn nhất** vẫn đúng. Nếu muốn tính ranh giới nghiêm ngặt riêng cho từng vị trí, phải chọn và chứng minh quy tắc xử lý các giá trị bằng nhau nhất quán.

### 8.2. Mã Python và phần tử canh gác

```python
def largest_rectangle_area(heights: list[int]) -> int:
    """Histogram cột rộng 1, chiều cao phải không âm."""
    if any(h < 0 for h in heights):
        raise ValueError("Chiều cao không được âm")

    stack: list[int] = []  # Chiều cao không giảm theo các chỉ số.
    best = 0
    n = len(heights)

    for i in range(n + 1):
        current = heights[i] if i < n else -1

        # -1 ở bước cuối nhỏ hơn mọi chiều cao không âm,
        # buộc tất cả chỉ số còn lại được pop.
        while stack and heights[stack[-1]] > current:
            height = heights[stack.pop()]
            left = stack[-1] if stack else -1
            width = i - left - 1
            best = max(best, height * width)

        if i < n:
            stack.append(i)

    return best


assert largest_rectangle_area([2, 1, 5, 6, 2, 3]) == 10
assert largest_rectangle_area([]) == 0
assert largest_rectangle_area([5]) == 5
assert largest_rectangle_area([2, 2]) == 4
assert largest_rectangle_area([0, 0, 0]) == 0
```

Ta không **thêm** chiều cao `-1` vào mảng dữ liệu thật. Đây chỉ là giá trị canh gác khi `i=n` để xóa hết stack, gồm cả những cột có chiều cao `0`. Nó đơn giản hóa xử lý các cột chưa có biên phải khi kết thúc.

Mỗi chỉ số cột được push tối đa một lần và pop tối đa một lần. Toàn thuật toán có thời gian `O(n)`; bộ nhớ phụ của stack `O(n)` trong trường hợp xấu.

### 8.3. Vết tính diện tích lớn nhất

Với `[2,1,5,6,2,3]`:

- Tại `i=1`, gặp chiều cao `1`: pop cột cao `2` ở `j=0`, rộng `1`, diện tích `2`.
- Tại `i=4`, gặp chiều cao `2`: pop cột cao `6` ở `j=3`, rộng `1`, diện tích `6`.
- Vẫn tại `i=4`, pop cột cao `5` ở `j=2`. Đỉnh còn lại là chỉ số `1` với chiều cao `1`; rộng `4-1-1=2`, diện tích `5*2=10`.
- Các lần pop còn lại không tạo diện tích lớn hơn `10`.

Khi thiết kế các thuật toán dạng “tìm hai biên”, hãy xác định **biên trái/phải có nằm trong hình chữ nhật hay không**. Hai cột chặn thấp hơn không được tính vào chiều rộng, vì vậy công thức có `-1`.

## 9. Phần tử trùng và bài toán đóng góp của từng phần tử

Với bài toán tìm phần tử gần nhất, dấu bằng quyết định phần tử bằng nhau có được coi là đáp án hay không. Ở một số bài toán đếm đóng góp như **tổng giá trị nhỏ nhất của mọi mảng con**, dấu bằng còn quyết định **mảng con nào được gán cho vị trí nào**, nhằm tránh đếm trùng.

Giả sử mỗi vị trí `i` có giá trị `A[i]`. Muốn đếm số mảng con mà `A[i]` được chọn làm giá trị nhỏ nhất đại diện, một quy tắc đúng là:

- Biên trái `P[i]`: vị trí gần nhất **nhỏ hơn nghiêm ngặt** `A[i]`.
- Biên phải `N[i]`: vị trí gần nhất **nhỏ hơn hoặc bằng** `A[i]`.

Khi đó số mảng con gán cho `i` là:

```text
(i - P[i]) * (N[i] - i)
```

Nếu không có biên trái thì `P[i]=-1`; nếu không có biên phải thì `N[i]=n`.

Ví dụ `A=[2,2]` có ba mảng con không rỗng: `[2]` tại vị trí 0, `[2]` tại vị trí 1 và `[2,2]`. Với quy tắc trên, vị trí `0` đóng góp `1` mảng con, vị trí `1` đóng góp `2` mảng con. Tổng là `3`, không bị đếm hai lần cho `[2,2]`.

**Quy tắc đối xứng cũng hợp lệ:** biên trái “nhỏ hơn hoặc bằng”, biên phải “nhỏ hơn nghiêm ngặt”. Điều không nên làm là chọn **cùng một quy tắc nghiêm ngặt** ở cả hai phía rồi mặc nhiên cho rằng các vị trí trùng nhau không làm đếm lặp hoặc bỏ sót.

Mục đích của ví dụ này là cho thấy bất biến thứ tự phải gắn với **đặc tả bài toán**, không chỉ với tên “stack tăng”.

## 10. Khi nào dùng stack đơn điệu, khi nào không?

Stack đơn điệu đặc biệt hiệu quả khi bài toán có đồng thời ba đặc điểm:

1. Dữ liệu có **thứ tự vị trí** cố định, thường là dãy hoặc dòng sự kiện.
2. Cần phần tử **gần nhất** thỏa quan hệ `<`, `<=`, `>` hoặc `>=`; hoặc cần ranh giới của một đoạn mà một phần tử có tính chất cực trị.
3. Một ứng viên có thể **bị loại vĩnh viễn** khi gặp phần tử làm nó không còn hữu ích, cho phép dùng `pop` theo LIFO.

### 10.1. So sánh với các cấu trúc khác

| Nhu cầu | Cấu trúc nên cân nhắc | Vì sao |
| --- | --- | --- |
| Phần tử lớn/nhỏ **gần nhất** về trái/phải trên một dãy | Stack đơn điệu | Bất biến loại ứng viên cho phép `O(n)` toàn dãy |
| Phần tử lớn nhất **trong cửa sổ trượt** kích thước `k` | **Deque đơn điệu**, không phải stack thuần | Phải loại cả phần tử hết hạn ở đầu cửa sổ và ứng viên yếu ở cuối |
| Truy xuất phần tử ưu tiên cao nhất trong tập cập nhật động | Heap/priority queue | Cho phép thêm và lấy phần tử cực trị theo ưu tiên, không cần gần nhất theo vị trí |
| Tìm phần tử theo khóa bất kỳ | Bảng băm hoặc cây tìm kiếm | Stack đơn điệu không cung cấp tra cứu tùy ý nhanh |
| Duy trì nhiều truy vấn khoảng và cập nhật | Segment tree hoặc cấu trúc khoảng phù hợp | Stack thường phù hợp với một lượt xử lý theo thứ tự hơn là cập nhật/phân tích động tùy ý |

**Stack đơn điệu và deque đơn điệu không giống nhau.** Một deque đơn điệu phục vụ cửa sổ trượt thường chứa chỉ số theo giá trị giảm dần để lấy maximum, đồng thời xóa chỉ số **hết hạn khỏi đầu deque**. Stack chỉ cho phép loại khỏi đỉnh, nên không tự xử lý được điều kiện hết hạn ở đầu.

### 10.2. Dữ liệu đến theo luồng

Với *next greater* quét trái sang phải, có thể xử lý từng phần tử khi nó đến và trả đáp án cho các ứng viên bị pop. Nhưng những ứng viên còn trong stack phải tiếp tục chờ tương lai; không thể biết chắc chúng sẽ có phần tử lớn hơn hay không trước khi luồng kết thúc hoặc trước khi giới hạn quan sát được xác định.

Với dữ liệu dài hoặc vô hạn, số ứng viên chưa được giải quyết có thể tăng lớn; tổng thời gian xử lý một tiền tố `n` vẫn tuyến tính, nhưng bộ nhớ của các ứng viên có thể đạt `O(n)`. Nếu dữ liệu bị cập nhật các vị trí cũ trong khi đang xử lý, bất biến dựa trên tiền tố đã quét có thể bị phá, và cần xử lý lại hoặc dùng cấu trúc dữ liệu khác.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Không nói rõ “lớn hơn” có cho phép bằng nhau | Sai đáp án với phần tử trùng | Ghi rõ `>` hay `>=` và chọn dấu pop tương ứng |
| Quên stack chứa **chỉ số**, tưởng chứa giá trị | Sai khi gán kết quả/khoảng cách | Luôn chú thích đơn vị của phần tử trong stack |
| Quét trái sang phải nhưng gán đáp án cho `i` khi pop | Nhầm thuật toán tìm *next* với *previous* | Với next: gán cho chỉ số **bị pop**; với previous: hỏi **đỉnh còn lại** |
| Gán `answer[j]=i` khi `A[i]` chỉ bằng `A[j]` trong bài strictly greater | Chọn sai phần tử gần nhất | Dùng `<` để pop trong NGE nghiêm ngặt |
| Kết luận `O(n²)` vì `while` nằm trong `for` | Đánh giá sai độ phức tạp | Đếm tổng số push/pop: mỗi chỉ số tối đa một lần |
| Quên xử lý chỉ số còn trong stack | Bỏ sót phần tử không có đáp án | Khởi tạo kết quả bằng `-1` hoặc `0` theo đặc tả |
| Dùng `stack[-1]` mà không kiểm tra rỗng | Lỗi truy cập ngoài phạm vi | Kiểm tra `while stack` hoặc `if stack` |
| Dùng giá trị để phân biệt hai phần tử trùng | Mất vị trí gốc và khoảng cách | Lưu chỉ số hoặc cặp vị trí/giá trị |
| Dùng công thức histogram với biên chưa thống nhất | Sai chiều rộng, thường lệch 1 | Định nghĩa rõ biên là cột chặn không thuộc diện tích |
| Dùng cùng toán tử nghiêm ngặt cho cả hai biên khi đếm đóng góp | Có thể đếm trùng hoặc thiếu mảng con | Chọn một biên nghiêm ngặt, một biên không nghiêm ngặt |
| Dùng stack cho sliding-window maximum mà không xử lý phần tử hết hạn | Giữ lại chỉ số ngoài cửa sổ | Dùng deque đơn điệu |
| Giả sử một lượt pop tối đa `O(1)` | Đánh giá sai độ trễ một lần xử lý | Phân biệt chi phí **mỗi lượt xấu nhất** và **khấu hao** |

### 11.1. Các ca kiểm thử nên có

```python
assert next_greater_indices([]) == []
assert next_greater_indices([7]) == [-1]
assert next_greater_indices([1, 2, 3]) == [1, 2, -1]
assert next_greater_indices([3, 2, 1]) == [-1, -1, -1]
assert next_greater_indices([3, 3, 4]) == [2, 2, -1]
assert next_greater_indices([-4, -2, -3, 0]) == [1, 3, 3, -1]
assert previous_smaller_indices([2, 2, 1]) == [-1, -1, -1]
assert daily_temperatures([40]) == [0]
assert largest_rectangle_area([1, 2, 3, 4]) == 6
assert largest_rectangle_area([4, 3, 2, 1]) == 6
```

Hai kiểm thử histogram cuối có kết quả `6` do hình chữ nhật cao `2` rộng `3` hoặc cao `3` rộng `2`. Kiểm thử tăng, giảm, bằng nhau, âm (cho NGE) và rỗng giúp phát hiện lỗi dấu bằng, thiếu xử lý sentinel hoặc sai công thức biên.

## 12. Bài tập vận dụng

**Bài 1 — NGE và vết stack.** Với `A=[4,2,5,3,6]`, hãy tính chỉ số phần tử lớn hơn nghiêm ngặt gần nhất ở bên phải của từng vị trí. Ghi stack từ đáy đến đỉnh sau mỗi lượt.

**Bài 2 — Xử lý bằng nhau.** Với `A=[2,2,3,2]`, tìm kết quả khi yêu cầu (a) lớn hơn nghiêm ngặt ở bên phải và (b) lớn hơn **hoặc bằng** ở bên phải. Điều kiện pop khác nhau thế nào?

**Bài 3 — Phần tử nhỏ hơn bên trái.** Cho `A=[5,1,4,4,2]`, tìm chỉ số phần tử nhỏ hơn nghiêm ngặt gần nhất bên trái. Mô tả bất biến giá trị của stack cần dùng.

**Bài 4 — Chi phí khấu hao.** Xét `n` phần tử được quét qua một stack đơn điệu. Chứng minh không thể có nhiều hơn `n` lần pop trên toàn bộ phép duyệt, dù một vòng `while` riêng lẻ có thể chạy rất nhiều lần.

**Bài 5 — Nhiệt độ.** Với `T=[70,72,72,69,75]`, mỗi ngày cần đợi bao nhiêu ngày để gặp nhiệt độ **cao hơn nghiêm ngặt**?

**Bài 6 — Histogram.** Cho `H=[2,1,4,5,1,3,3]`. Tìm diện tích hình chữ nhật lớn nhất và nêu các cột tạo nên hình chữ nhật đó.

**Bài 7 — Đếm mảng con.** Với `A=[2,2]`, dùng biên trái nhỏ hơn nghiêm ngặt và biên phải nhỏ hơn hoặc bằng để tính số mảng con được gán cho từng vị trí. Vì sao không đếm trùng mảng con `[2,2]`?

**Bài 8 — Lựa chọn cấu trúc.** Một hệ thống cần (a) giá trị cao nhất trong **cửa sổ 60 phút gần nhất** và (b) phần tử cao hơn tiếp theo sau mỗi sự kiện trong dãy đã ghi. Với từng yêu cầu, nên chọn stack đơn điệu hay deque đơn điệu? Giải thích.

<details>
<summary>Gợi ý đáp án</summary>

1. Kết quả `[2,2,4,4,-1]`. Stack: sau `4@0` là `[0]`; sau `2@1` là `[0,1]`; tại `5@2` pop `1` và `0` rồi còn `[2]`; sau `3@3` là `[2,3]`; tại `6@4` pop `3` và `2` rồi còn `[4]`.
2. (a) NGE nghiêm ngặt: `[2,2,-1,-1]`, dùng pop khi đỉnh `<` giá trị hiện tại. (b) NGE cho phép bằng: `[1,2,-1,-1]`, dùng pop khi đỉnh `<=` giá trị hiện tại.
3. `[-1,-1,1,1,1]`. Sau khi pop các giá trị `>=` giá trị hiện tại, các giá trị trong stack tăng nghiêm ngặt và đỉnh (nếu có) là phần tử nhỏ hơn gần nhất ở bên trái.
4. Mỗi chỉ số được push đúng một lần; sau khi pop, chỉ số đó không được push lại. Vì thế tổng số pop `<=n`. Cùng với `n` lần push và chi phí kiểm tra vòng lặp tuyến tính, tổng thời gian `O(n)`.
5. `[1,3,2,1,0]`. Hai ngày `72` bằng nhau không tính là nóng hơn, nên cả hai chờ đến ngày có `75`.
6. Diện tích lớn nhất là `8`, từ hai cột có chiều cao `4` và `5` ở chỉ số `2`, `3`: hình chữ nhật cao `4`, rộng `2`.
7. Với chỉ số `0`, có `1` mảng con được gán; với chỉ số `1`, có `2` mảng con. Tổng `3`; quy tắc hòa của các giá trị bằng nhau giao mảng con `[2,2]` cho một vị trí duy nhất.
8. (a) Deque đơn điệu vì phải loại phần tử hết hạn ở **đầu** cửa sổ và loại ứng viên yếu ở **cuối**; (b) stack đơn điệu quét từ trái sang phải, xử lý ứng viên khi có sự kiện cao hơn.

</details>

## 13. Ghi nhớ

**Ngăn xếp đơn điệu là stack có một bất biến thứ tự được duy trì bằng cách pop các ứng viên không còn phù hợp.** Nó không yêu cầu đầu vào đã sắp xếp. Với bài toán tìm phần tử gần nhất, hãy xác định trước **hướng quét, chiều so sánh, có cho phép bằng nhau hay không và ai nhận đáp án khi pop**.

Hai lập luận phải đi cùng nhau: **tính đúng** đến từ bất biến về những ứng viên chưa được giải quyết và quan hệ thứ tự; **tính hiệu quả** đến từ việc mỗi chỉ số chỉ được push và pop tối đa một lần, cho `O(n)` thời gian và `O(n)` bộ nhớ phụ. Khi cần biên trái/phải của cột histogram, span của giá hoặc đóng góp của phần tử vào mảng con, cùng một mẫu tư duy này vẫn hữu ích—nhưng điều kiện pop và xử lý giá trị trùng phải được chọn theo đúng đặc tả.
