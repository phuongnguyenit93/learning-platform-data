# Thực hiện tuần tự, lựa chọn và lặp

Một chương trình tính tiền mua hàng có thể phải đọc đơn giá, kiểm tra số lượng, tính thành tiền, xét điều kiện miễn phí vận chuyển và thực hiện cùng quy trình cho nhiều đơn hàng. Nhìn bề ngoài đây là một công việc duy nhất, nhưng cách chương trình vận hành phụ thuộc vào ba cấu trúc điều khiển nền tảng:

- **Thực hiện tuần tự (sequence):** làm các bước theo một thứ tự xác định.
- **Lựa chọn (selection):** quyết định nhánh thực hiện theo một điều kiện.
- **Lặp (iteration):** thực hiện một khối thao tác nhiều lần trong khi hoặc cho đến khi điều kiện xác định được thỏa.

Ba cấu trúc này là nền tảng để mô tả và triển khai phần lớn thuật toán có cấu trúc. Chúng kết nối tư duy tính toán với logic mệnh đề, thao tác trên dữ liệu, bất biến, độ phức tạp và việc chương trình xử lý yêu cầu từ hệ điều hành, mạng hoặc cơ sở dữ liệu. Điều quan trọng không chỉ là nhớ cú pháp `if` và `for`, mà còn biết **trạng thái thay đổi ra sao, vì sao nhánh được chọn, điều gì khiến vòng lặp dừng và kết quả nào được bảo đảm**.

## 1. Từ đặc tả bài toán đến luồng điều khiển

Một **thuật toán** là tập hữu hạn các quy tắc, bước tính toán được xác định đủ rõ để giải một lớp bài toán. Khi viết chương trình, ta cần làm rõ:

1. **Đầu vào:** giá trị hoặc trạng thái ban đầu nào được cung cấp?
2. **Đầu ra:** kết quả có ý nghĩa gì, thuộc miền giá trị nào?
3. **Tiền điều kiện:** điều gì phải đúng về dữ liệu trước khi chạy?
4. **Hậu điều kiện:** nếu kết thúc thành công, điều gì phải đúng về kết quả và trạng thái?
5. **Luồng điều khiển:** bước nào chạy trước, điều kiện nào chọn nhánh và thao tác nào lặp lại?

Ví dụ, đặc tả hàm tính tổng của `n` số nguyên không chỉ nói “cộng các số”. Ta cần biết `n` có thể bằng 0 hay không, số nguyên có thể âm không, tổng có được phép tràn kiểu dữ liệu không, và danh sách đầu vào có bị sửa không. Sau đó mới chọn luồng điều khiển phù hợp.

### Trạng thái của chương trình

**Trạng thái (state)** gồm các giá trị hiện tại có ảnh hưởng đến những bước tiếp theo: biến, phần tử mảng, vị trí đọc tệp, bản ghi dữ liệu hoặc thông tin về lỗi. Lệnh gán `x = x + 1` trong Python có nghĩa **tính giá trị mới từ giá trị cũ rồi gán lại cho `x`**, không phải phương trình đại số `x=x+1`.

Ví dụ:

```python
x = 2
x = x + 3
x = x * 2
print(x)  # 10
```

Ta có thể mô phỏng từng bước:

| Bước | Thao tác | `x` sau bước |
| --- | --- | ---: |
| Khởi tạo | `x = 2` | 2 |
| Cập nhật | `x = x + 3` | 5 |
| Cập nhật | `x = x * 2` | 10 |

Đảo thứ tự hai phép cập nhật cho kết quả khác: từ `x=2`, nếu nhân 2 trước rồi cộng 3 thì được 7. Đó là lý do **thứ tự thực hiện** phải là một phần của lời giải.

## 2. Thực hiện tuần tự: khi các bước phụ thuộc lẫn nhau

**Thực hiện tuần tự** là cơ chế chạy các lệnh theo thứ tự được quy định, mỗi bước sử dụng trạng thái do các bước trước tạo ra. Trong mã dạng thủ tục đơn giản, lệnh kế tiếp chạy khi lệnh trước hoàn tất bình thường, trừ khi có cơ chế chuyển hướng như `return`, ngoại lệ hoặc lời gọi không kết thúc.

Ví dụ tính thành tiền bằng **đơn vị đồng nguyên**:

```python
unit_price = 25_000
quantity = 3

subtotal = unit_price * quantity
discount = 5_000
total = subtotal - discount

print(total)  # 70000
```

Trình tự ở đây là:

```text
Nhận đơn giá và số lượng
          |
          v
Tính subtotal = unit_price * quantity
          |
          v
Xác định discount
          |
          v
Tính total = subtotal - discount
          |
          v
Trả kết quả
```

Không thể tính đúng `total` trước khi biết `subtotal` và `discount`, trừ khi biểu thức được viết lại theo cách tương đương. **Phụ thuộc dữ liệu** giúp xác định thứ tự cần thiết, còn những thao tác độc lập có thể được sắp xếp lại nếu không thay đổi hành vi quan sát được.

### Phân biệt biểu thức và tác dụng phụ

Các phép tính thuần túy như `a+b` chỉ tạo ra giá trị. Nhưng thao tác như ghi tệp, gửi yêu cầu HTTP hoặc cập nhật cơ sở dữ liệu có **tác dụng phụ**: nó làm thay đổi một trạng thái bên ngoài hàm.

Ví dụ:

```text
1. Ghi kết quả vào cơ sở dữ liệu
2. Gửi thông báo "Đã lưu thành công"
```

Nếu đảo thứ tự, người dùng có thể nhận thông báo trước khi dữ liệu thực sự được lưu. Nếu ghi dữ liệu thất bại, việc gửi thông báo sai còn tạo ra mâu thuẫn. Vì vậy, tính tuần tự có ý nghĩa cả trong thuật toán lẫn quy trình làm việc với hệ thống.

Tuy nhiên, **thứ tự lệnh trong một tiến trình không tự bảo đảm giao dịch nguyên tử**. Đối với nhiều thao tác ghi liên quan nhau, còn cần cơ chế transaction, xử lý lỗi và quy định thời điểm xác nhận thành công.

## 3. Lựa chọn: rẽ nhánh dựa trên điều kiện logic

**Lựa chọn** cho chương trình thực hiện những bước khác nhau tùy một biểu thức điều kiện. Trong logic hai giá trị, điều kiện có kết quả **đúng** hoặc **sai**.

Ví dụ, một cửa hàng quy định miễn phí vận chuyển nếu tổng tiền hàng **từ 200.000 đồng trở lên**:

```python
subtotal = 230_000

if subtotal >= 200_000:
    shipping_fee = 0
else:
    shipping_fee = 30_000

payable = subtotal + shipping_fee
print(payable)  # 230000
```

Điều kiện `subtotal >= 200_000` xác định nhánh. Nếu `subtotal=200_000`, điều kiện vẫn **đúng**. Việc chọn `>=` thay vì `>` quyết định chính xác hành vi ở giá trị biên.

### Sơ đồ điều khiển của một phép lựa chọn

```mermaid
flowchart TD
    A["Có subtotal hợp lệ"] --> B{"subtotal >= 200000?"}
    B -- "Đúng" --> C["shipping_fee = 0"]
    B -- "Sai" --> D["shipping_fee = 30000"]
    C --> E["payable = subtotal + shipping_fee"]
    D --> E
    E --> F["Trả payable"]
```

Hình thoi biểu thị **điểm quyết định**; sau hai nhánh, luồng điều khiển được nối lại. Với cấu trúc `if/else` này, đúng một trong hai khối được thực hiện.

### `if`, `elif` và `else`

Khi có nhiều mức phân loại, có thể dùng chuỗi nhánh có thứ tự:

```python
def classify_score(score: int) -> str:
    if not 0 <= score <= 100:
        raise ValueError("Điểm phải trong [0, 100]")
    if score >= 85:
        return "Giỏi"
    elif score >= 70:
        return "Khá"
    elif score >= 50:
        return "Đạt"
    else:
        return "Chưa đạt"
```

Các điều kiện được kiểm tra từ trên xuống. Ngay khi một nhánh phù hợp được chọn, những nhánh còn lại trong chuỗi đó bị bỏ qua. Điều kiện `score >= 85` phải được xét **trước** `score >= 70`; nếu đảo thứ tự, điểm 90 sẽ bị xếp vào nhánh “Khá”.

| Điểm | Nhánh đầu tiên đúng | Kết quả |
| ---: | --- | --- |
| 49 | Không có ngưỡng nào ở trên | Chưa đạt |
| 50 | `score >= 50` | Đạt |
| 70 | `score >= 70` | Khá |
| 85 | `score >= 85` | Giỏi |
| 100 | `score >= 85` | Giỏi |
| 101 | Không thuộc miền hợp lệ | Lỗi dữ liệu |

### Nhiều `if` độc lập khác với chuỗi `if/elif`

Các lệnh `if` độc lập có thể **cùng thực hiện**, trong khi `if/elif/else` chỉ chọn một nhánh của chuỗi.

```python
flags = []
temperature = 39
humidity = 90

if temperature >= 38:
    flags.append("Nhiệt độ cao")
if humidity >= 85:
    flags.append("Độ ẩm cao")

print(flags)  # Cả hai cảnh báo
```

Nếu thay bằng `if ... elif ...`, chương trình sẽ chỉ giữ một cảnh báo, dù cả hai điều kiện đều đúng. Cần quyết định **các trường hợp có loại trừ nhau không** trước khi chọn cú pháp.

## 4. Điều kiện Boolean và quy tắc ưu tiên

Một điều kiện có thể được ghép từ các phép so sánh bằng các toán tử logic:

- `and`: đúng khi **cả hai** vế đúng.
- `or`: đúng khi **ít nhất một** vế đúng.
- `not`: đảo giá trị đúng/sai.

| `A` | `B` | `A and B` | `A or B` | `not A` |
| --- | --- | --- | --- | --- |
| Sai | Sai | Sai | Sai | Đúng |
| Sai | Đúng | Sai | Đúng | Đúng |
| Đúng | Sai | Sai | Đúng | Sai |
| Đúng | Đúng | Đúng | Đúng | Sai |

**Ví dụ:** chỉ cho phép người học mở bài kiểm tra khi đã đăng nhập **và** có quyền truy cập khóa:

```python
if is_logged_in and has_course_access:
    show_quiz()
else:
    show_access_message()
```

Nếu dùng `or` ở đây, chỉ cần thỏa một điều kiện là đủ, có thể dẫn tới sai quy tắc phân quyền.

### Ưu tiên toán tử và dấu ngoặc

Trong Python, `not` có mức ưu tiên cao hơn `and`, và `and` cao hơn `or`. Dù vậy, với điều kiện dài, nên đặt ngoặc để diễn tả ý định:

```python
eligible = (age >= 18 and has_valid_id) or has_special_approval
```

Quy tắc này khác với:

```python
eligible = age >= 18 and (has_valid_id or has_special_approval)
```

Ví dụ người có `age=16`, `has_valid_id=False` và `has_special_approval=True`: biểu thức đầu đúng, biểu thức thứ hai sai. Chỉ thêm hoặc chuyển dấu ngoặc đã thay đổi **quy tắc nghiệp vụ**.

### Đánh giá ngắn mạch (short-circuit)

Trong Python, toán tử `and` và `or` có thể bỏ qua vế phải khi kết quả đã được xác định. Đây là cơ chế **đánh giá ngắn mạch**.

```python
items = []
if items and items[0] == "admin":
    print("Có phần tử đầu là admin")
```

Vì `items` rỗng, Python không đánh giá `items[0]`, nên tránh lỗi truy cập chỉ số. Một ví dụ dùng điều kiện rõ hơn:

```python
if len(items) > 0 and items[0] == "admin":
    print("Có phần tử đầu là admin")
```

Không nên gắn các tác dụng phụ quan trọng vào vế phải rồi mặc định nó **luôn được chạy**, vì ngắn mạch có thể bỏ qua vế đó.

## 5. Lặp: xử lý một tập phần tử hoặc thực hiện tới khi đạt mục tiêu

**Vòng lặp (loop)** là cấu trúc lặp lại một khối thao tác. Vòng lặp có thể được điều khiển bởi:

- **Số lần hoặc tập phần tử xác định:** ví dụ xử lý từng dòng trong danh sách; thường dùng `for`.
- **Một điều kiện trạng thái:** ví dụ tiếp tục tìm đến khi hết khoảng tìm kiếm; thường dùng `while`.

### Duyệt tập dữ liệu bằng `for`

```python
scores = [7, 9, 6, 8]
total = 0

for score in scores:
    total = total + score

print(total)  # 30
```

Vòng lặp có bốn lượt, mỗi lượt lấy một phần tử và cập nhật `total`. Theo cách hiểu đơn giản, `total` là **biến tích lũy (accumulator)**.

| Lượt | `score` | `total` trước lượt | `total` sau lượt |
| ---: | ---: | ---: | ---: |
| 1 | 7 | 0 | 7 |
| 2 | 9 | 7 | 16 |
| 3 | 6 | 16 | 22 |
| 4 | 8 | 22 | 30 |

**Trường hợp rỗng:** nếu `scores=[]`, thân vòng lặp không chạy lần nào và `total` vẫn là 0. Điều này hợp lý với tổng của tập rỗng theo quy ước thông thường, nhưng **trung bình cộng** của tập rỗng không thể tính bằng cách chia cho số phần tử 0.

### Lặp theo điều kiện với `while`

```python
balance = 23
step = 5

while balance >= step:
    balance -= step

print(balance)  # 3
```

Mỗi lượt giảm `balance` đi 5. Vòng lặp dừng khi `balance < 5`. Nếu `step=0` mà không kiểm tra đầu vào, điều kiện vẫn đúng nhưng `balance` không đổi, khiến vòng lặp có nguy cơ chạy mãi.

Với bài toán lấy phần dư, dùng trực tiếp `balance % step` là gọn hơn khi `step>0`; ví dụ `23 % 5 == 3`. Vòng lặp trên vẫn hữu ích để hiểu **cơ chế lặp và điều kiện dừng**.

### So sánh `for` và `while`

| Tình huống | Cấu trúc dễ hiểu | Lý do |
| --- | --- | --- |
| Duyệt từng phần tử trong danh sách | `for item in items` | Số lượt gắn với số phần tử có sẵn. |
| Chạy đúng `n` lượt | `for i in range(n)` | Biết số lượt; xử lý cả `n=0`. |
| Lặp đến khi hội tụ hoặc đến điều kiện dừng | `while condition` | Không biết trước chính xác số lượt. |
| Nhận dữ liệu đến tín hiệu kết thúc | `while` hoặc `for` trên nguồn dữ liệu | Cần xác định khi nào nguồn kết thúc. |

`while` cũng có thể diễn đạt hành vi của `for`, và ngược lại có trường hợp chuyển đổi được. Hãy ưu tiên cấu trúc giúp **điều kiện dừng và dữ liệu thay đổi** dễ kiểm tra nhất.

## 6. Trạng thái, bất biến và điều kiện kết thúc vòng lặp

Vòng lặp chỉ đáng tin khi ta hiểu điều gì đúng **trước mỗi lượt**, cách nó được duy trì và vì sao vòng lặp sẽ kết thúc. Hai khái niệm hỗ trợ là:

**Bất biến vòng lặp (loop invariant):** tính chất phải đúng ở điểm kiểm tra điều kiện của mỗi lượt, kể cả lúc ban đầu và khi vòng lặp kết thúc.

**Đại lượng tiến triển (variant/ranking function):** đại lượng có cận dưới và giảm nghiêm ngặt qua những lượt không kết thúc, giúp lập luận không có vòng lặp vô hạn trong các giả định đã nêu.

### Ví dụ: tính tổng từ 1 đến `n`

Giả sử `n` là số nguyên không âm. Ta muốn tính:

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

Một thuật toán dùng vòng lặp:

```python
def sum_first_n(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    total = 0
    i = 1
    while i <= n:
        total += i
        i += 1
    return total
```

Ở đầu mỗi lượt, có thể dùng bất biến:

\[
1\le i\le n+1,\qquad
total=\sum_{k=1}^{i-1}k=\frac{(i-1)i}{2}.
\]

**Khởi tạo:** `i=1`, `total=0`, đúng bằng tổng của không phần tử.

**Duy trì:** nếu `i\le n`, cộng `i` vào `total` rồi tăng `i` lên 1. Khi đó `total` bằng tổng từ 1 đến `i-1` của lượt kế tiếp.

**Kết thúc:** vòng lặp dừng khi `i>n`. Kết hợp bất biến `i\le n+1`, ta có `i=n+1` và `total=n(n+1)/2`.

**Tiến triển:** với mỗi lượt còn chạy, đại lượng nguyên không âm `n-i+1` giảm 1; vì vậy vòng lặp dừng sau hữu hạn lượt.

Nếu `n=0`, vòng lặp không chạy và trả 0, phù hợp công thức. Trong Python, số nguyên có độ chính xác tùy ý, nhưng nếu triển khai trên kiểu số cố định trong ngôn ngữ khác, phải xét **tràn số** khi `n` lớn.

Mục đích của việc viết bất biến không phải trang trí phần giải thích. Nó là phương tiện kiểm tra xem một thuật toán có xử lý đúng mọi lượt, kể cả **lượt đầu, lượt cuối và trường hợp không có lượt nào**.

## 7. Kết hợp ba cấu trúc trong một bài toán thực tế

Một chương trình xử lý log dịch vụ nhận danh sách bản ghi yêu cầu. Mỗi bản ghi có:

- `status` bằng `"ok"` hoặc `"error"`;
- nếu `status == "ok"`, có thêm `duration_ms` là số nguyên không âm biểu thị thời gian xử lý;
- nếu `status == "error"`, trường `duration_ms` không cần có.

Yêu cầu: đếm tổng số yêu cầu, số thành công, số lỗi, số yêu cầu thành công **chậm hơn ngưỡng** và thời gian trung bình của các yêu cầu thành công. Nếu không có yêu cầu thành công, trung bình được trả là `None`.

### 7.1. Đặc tả trước khi viết mã

Cho danh sách `R` gồm `n` bản ghi. Đặt:

\[
\begin{aligned}
S &= \#\{r\in R:r.status="ok"\},\\
E &= \#\{r\in R:r.status="error"\},\\
L &= \#\{r\in R:r.status="ok"\land r.duration\_ms>T\}.
\end{aligned}
\]

`T` là ngưỡng được cung cấp, đo bằng mili giây. Các bản ghi có thời gian **bằng đúng `T`** không được tính là chậm, vì đặc tả dùng `>`.

Với dữ liệu hợp lệ, các hậu điều kiện:

\[
S+E=n,\qquad 0\le L\le S.
\]

Nếu `S>0`:

\[
\text{average}=\frac{\sum_{r.status="ok"}r.duration\_ms}{S}.
\]

Nếu `S=0`, không chia cho 0; kết quả trung bình là `None`. Hàm không sửa danh sách và các bản ghi đầu vào.

### 7.2. Cài đặt Python

```python
def summarize_requests(records: list[dict], slow_threshold_ms: int = 200) -> dict:
    if type(slow_threshold_ms) is not int or slow_threshold_ms < 0:
        raise ValueError("Ngưỡng phải là số nguyên không âm")

    success = 0
    errors = 0
    slow_success = 0
    sum_duration = 0

    for record in records:
        status = record["status"]

        if status == "error":
            errors += 1
        elif status == "ok":
            duration = record["duration_ms"]
            if type(duration) is not int or duration < 0:
                raise ValueError("Thời gian phải là số nguyên không âm")

            success += 1
            sum_duration += duration

            if duration > slow_threshold_ms:
                slow_success += 1
        else:
            raise ValueError("Trạng thái không hợp lệ")

    average = sum_duration / success if success > 0 else None

    return {
        "total": success + errors,
        "success": success,
        "errors": errors,
        "slow_success": slow_success,
        "average_success_ms": average,
    }


sample = [
    {"status": "ok", "duration_ms": 120},
    {"status": "error"},
    {"status": "ok", "duration_ms": 240},
    {"status": "ok", "duration_ms": 180},
    {"status": "error"},
]

print(summarize_requests(sample))
# {'total': 5, 'success': 3, 'errors': 2,
#  'slow_success': 1, 'average_success_ms': 180.0}
```

Đây là ví dụ minh họa với giả định `records` là danh sách các từ điển có trường phù hợp. Nếu bản ghi thiếu khóa, Python có thể phát sinh `KeyError`. Một API tiếp nhận dữ liệu bên ngoài thường cần xác thực cấu trúc bản ghi và xác định kiểu lỗi trả về trước khi gọi hàm xử lý chính.

### 7.3. Nhận diện ba cấu trúc trong hàm

| Cấu trúc | Vị trí | Vai trò |
| --- | --- | --- |
| Tuần tự | Khởi tạo bộ đếm, duyệt, tính trung bình, trả kết quả | Các bước có thứ tự và dùng kết quả trước đó. |
| Lựa chọn | `if status == "error"` / `elif status == "ok"` | Chọn quy tắc xử lý tùy loại bản ghi. |
| Lựa chọn lồng nhau | `if duration > slow_threshold_ms` | Chỉ kiểm tra chậm với bản ghi thành công. |
| Lặp | `for record in records` | Xử lý đúng một lần cho từng bản ghi. |

Với năm bản ghi trong mẫu, kết quả là `S=3`, `E=2`, `L=1`, tổng thời gian thành công `120+240+180=540` và trung bình `540/3=180` ms.

### 7.4. Bất biến của vòng lặp xử lý log

Sau khi đã xử lý `k` bản ghi đầu tiên:

1. `success` bằng số bản ghi `"ok"` trong tiền tố độ dài `k`.
2. `errors` bằng số bản ghi `"error"` trong cùng tiền tố.
3. `success + errors = k`.
4. `sum_duration` bằng tổng thời gian của những bản ghi thành công đã xử lý.
5. `slow_success` bằng số bản ghi thành công có thời gian `>T` trong tiền tố ấy.

Ban đầu `k=0` và mọi bộ đếm bằng 0, nên bất biến đúng. Mỗi lượt duyệt tăng chính xác một trong hai bộ đếm `success` hoặc `errors` cho bản ghi hợp lệ, đồng thời cập nhật các tổng liên quan. Vì thế bất biến được duy trì. Khi duyệt hết `n` bản ghi, thay `k=n` cho các hậu điều kiện mong muốn.

Đây là **bài toán đếm và tích lũy**: nhiều thống kê được tính trong **một lượt duyệt**, không cần tạo một danh sách trung gian riêng cho từng tiêu chí.

## 8. Thao tác chuyển luồng: `break`, `continue` và `return`

Các cấu trúc cơ bản có thể được mở rộng bằng những lệnh thay đổi thời điểm tiếp tục.

**`break`** thoát khỏi vòng lặp gần nhất. Nó phù hợp khi đã có kết quả và không cần xét thêm phần tử:

```python
values = [2, 4, 7, 10]
found = False

for value in values:
    if value % 2 != 0:
        found = True
        break

print(found)  # True
```

**`continue`** bỏ qua phần còn lại của lượt hiện tại rồi chuyển sang lượt tiếp:

```python
values = [3, -1, 5, -2]
total_nonnegative = 0

for value in values:
    if value < 0:
        continue
    total_nonnegative += value

print(total_nonnegative)  # 8
```

**`return`** kết thúc lời gọi hàm và trả kết quả. Trong một hàm tìm kiếm, có thể trả về ngay khi tìm được phần tử:

```python
def first_index(values: list[int], target: int) -> int:
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


print(first_index([4, 7, 4], 4))  # 0
print(first_index([], 4))        # -1
```

Khác với `break`, `return` rời khỏi **toàn bộ hàm**. Cả hai có thể khiến thuật toán kết thúc sớm, nhưng **hậu điều kiện** vẫn phải đúng trên mọi đường ra.

Trong vòng lặp `while`, sử dụng `continue` trước bước cập nhật biến điều khiển có thể gây lặp vô hạn:

```python
# Ví dụ lỗi: không chạy đoạn mã này trong thực tế nếu chưa sửa.
i = 0
while i < 3:
    if i == 1:
        continue  # i không tăng nữa -> lặp mãi tại i = 1
    i += 1
```

Cách an toàn là bảo đảm **mọi đường thực thi** trong thân vòng lặp đều tạo tiến triển hoặc kết thúc. Cũng có thể biểu đạt lại điều kiện để tránh `continue` không cần thiết.

## 9. Vòng lặp lồng nhau và chi phí tính toán

Một vòng lặp có thể chứa vòng lặp khác. Ví dụ, duyệt tất cả cặp vị trí `(i,j)` với `i<j`:

```python
def count_equal_pairs(values: list[int]) -> int:
    n = len(values)
    count = 0
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] == values[j]:
                count += 1
    return count


print(count_equal_pairs([1, 2, 1, 1]))  # 3
```

Với `n` phần tử, số cặp được kiểm tra là:

\[
(n-1)+(n-2)+\cdots+1=\frac{n(n-1)}{2},
\]

nên thời gian là `O(n^2)` nếu mỗi phép so sánh có chi phí hằng số. Bộ nhớ phụ của cách đếm trên là `O(1)`.

Một giải pháp khác dùng từ điển đếm số lần đã gặp:

```python
def count_equal_pairs_fast(values: list[int]) -> int:
    seen = {}
    count = 0
    for value in values:
        count += seen.get(value, 0)
        seen[value] = seen.get(value, 0) + 1
    return count
```

Khi gặp một phần tử có giá trị `v`, số cặp mới với phần tử trước đó đúng bằng số lần `v` đã xuất hiện. Với hàm băm và thao tác từ điển chi phí kỳ vọng hằng số, cách này cần **`O(n)` thời gian kỳ vọng** và **`O(u)` bộ nhớ**, trong đó `u` là số giá trị phân biệt. Trường hợp xấu của bảng băm có thể khác.

**Bài học:** cùng một vấn đề có thể được giải bằng các tổ hợp tuần tự, lựa chọn và lặp khác nhau. Cấu trúc điều khiển cho ta cách **diễn đạt thao tác**; lựa chọn **thuật toán và cấu trúc dữ liệu** mới quyết định những chi phí lớn.

### Tại sao không thể đếm số vòng lặp chỉ từ số từ khóa?

Đoạn mã có hai vòng lặp nhưng mỗi vòng chạy `n` lần **nối tiếp**, tổng cộng khoảng `2n` thao tác nên là `O(n)`. Trong khi hai vòng lặp **lồng nhau** mỗi vòng chạy `n` lần có thể tạo `n^2` lượt. Tuy nhiên, vòng lặp lồng nhau không tự động luôn là `O(n^2)`: giới hạn, điều kiện dừng và công việc trong từng lượt mới quyết định chi phí.

`break` có thể làm một số trường hợp chạy nhanh, nhưng nếu tồn tại đầu vào khiến vòng lặp duyệt hết, độ phức tạp **trường hợp xấu** vẫn phải xét lượt duyệt đầy đủ.

## 10. Sai lệch chỉ số và trường hợp biên

Nhiều lỗi thuật toán không xuất phát từ ý tưởng lớn mà từ **ranh giới lặp** và **thứ tự kiểm tra**.

### Lỗi lệch một đơn vị (off-by-one)

Trong Python, `range(n)` sinh các chỉ số `0` tới `n-1`. Vì thế:

```python
values = [10, 20, 30]

for i in range(len(values)):
    print(values[i])  # Đúng: i = 0, 1, 2
```

Đoạn sau truy cập ngoài phạm vi:

```python
# Ví dụ lỗi; sẽ phát sinh IndexError tại i == len(values).
for i in range(len(values) + 1):
    print(values[i])
```

Nếu chỉ cần các phần tử, `for value in values` thường rõ ràng hơn và tránh quản lý chỉ số thủ công.

### Trường hợp dữ liệu rỗng

Một hàm tính trung bình bằng `total / len(values)` sẽ chia cho 0 nếu danh sách rỗng. Đặc tả cần nói rõ nên trả lỗi, `None`, hay một quy ước riêng. Không có một đáp án đúng cho mọi nghiệp vụ.

### Kiểm tra thứ tự điều kiện

Giả sử cần xét phần tử thứ `i` trong một mảng. Điều kiện an toàn:

```python
if 0 <= i < len(values) and values[i] > 0:
    print("Giá trị dương")
```

Trong một ngôn ngữ đánh giá `and` ngắn mạch, phép truy cập chỉ diễn ra khi chỉ số hợp lệ. Đảo hai vế có thể gây lỗi trước khi kiểm tra chỉ số.

### Thay đổi danh sách khi đang duyệt

Xóa phần tử khỏi chính danh sách đang duyệt theo chỉ số hoặc bộ lặp có thể làm mất phần tử cần xét, thay đổi thứ tự hoặc gây lỗi tùy ngôn ngữ. Thường nên tạo kết quả mới bằng phép lọc, hoặc dùng cấu trúc duyệt có hợp đồng rõ về sửa đổi dữ liệu.

### Tràn số và giá trị số thực

Một bộ đếm tăng liên tục trên kiểu số nguyên cố định có thể tràn, khiến điều kiện `i < n` không còn tiến triển như dự kiến. Tương tự, dùng điều kiện `while x != target` với `x` là số thực cộng dần một bước nhỏ có thể không kết thúc do sai số làm tròn. Nên chọn tiêu chí dừng theo **giới hạn số lượt hoặc dung sai** khi thích hợp.

## 11. Phân biệt tính đúng, tính kết thúc và hiệu quả

Một thuật toán có thể cho kết quả đúng khi kết thúc, nhưng không phải lúc nào cũng kết thúc. Có thể có thuật toán luôn kết thúc và đúng nhưng quá chậm với khối lượng dữ liệu lớn. Đó là ba câu hỏi khác nhau:

| Khía cạnh | Câu hỏi | Công cụ suy luận |
| --- | --- | --- |
| **Tính đúng một phần** | Nếu kết thúc, kết quả có đúng không? | Tiền/hậu điều kiện, bất biến, phản ví dụ |
| **Tính kết thúc** | Có bảo đảm thoát vòng lặp trên đầu vào hợp lệ không? | Đại lượng tiến triển, cận trên số lượt |
| **Độ phức tạp** | Tốn bao nhiêu thời gian/bộ nhớ theo kích thước đầu vào? | Đếm phép toán, ký hiệu `O`, `\Theta`, `\Omega` khi phù hợp |

Một cách viết logic quen thuộc là **bộ ba Hoare**:

\[
\{P\}\;C\;\{Q\},
\]

với `P` là tiền điều kiện, `C` là chương trình và `Q` là hậu điều kiện. Phát biểu này có thể diễn đạt tính đúng một phần: khi `P` đúng và `C` kết thúc bình thường thì `Q` đúng. Để có tính đúng hoàn toàn, phải lập luận thêm rằng `C` kết thúc với đầu vào thỏa `P`.

Trong bài toán tính tổng `1+\cdots+n`, bất biến giúp chứng minh kết quả, còn `n-i+1` giúp chứng minh vòng lặp tiến tới kết thúc. Phân tích số lượt cho biết thuật toán lặp `n` lần, tức `O(n)` phép cộng, trong khi công thức trực tiếp `n(n+1)/2` chỉ cần số phép toán hằng số nếu xem phép toán trên số nguyên kích thước phù hợp có chi phí hằng số.

Không nên suy ra hiệu năng thực tế chỉ từ số dòng code. Một lệnh gọi cơ sở dữ liệu trong thân vòng lặp có thể tốn nhiều hơn hàng nghìn phép cộng trong bộ nhớ. Khi dữ liệu đủ lớn hoặc cần thời gian phản hồi nghiêm ngặt, phải tính chi phí tại những thành phần thực sự được sử dụng.

## 12. Ba cấu trúc trong hệ thống chạy thực tế

Những cấu trúc `sequence`, `selection` và `iteration` mô tả **luồng điều khiển logic**. Khi chương trình tương tác với các thành phần bên ngoài, các yếu tố như thời điểm chạy, lỗi, tính đồng thời hoặc độ trễ có thể làm xuất hiện nhiều đường thực thi hơn.

### 12.1. Hệ điều hành và xử lý tệp

Để xử lý một tệp văn bản, chương trình có thể:

1. **Tuần tự:** mở tệp rồi chuẩn bị biến đếm.
2. **Lặp:** đọc và xử lý từng dòng.
3. **Lựa chọn:** bỏ qua dòng trống, báo lỗi hoặc ghi nhận dòng hợp lệ.
4. **Tuần tự:** đóng tệp và trả kết quả.

Ví dụ:

```python
def count_nonempty_lines(path: str) -> int:
    count = 0
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                count += 1
    return count
```

`with` giúp giải phóng tài nguyên tệp khi rời khối, kể cả khi có ngoại lệ trong phạm vi quản lý của context manager. Tuy nhiên, mở tệp vẫn có thể thất bại vì tệp không tồn tại, thiếu quyền hoặc lỗi I/O. Đặc tả cần quyết định có để ngoại lệ lan truyền hay chuyển thành kết quả lỗi.

Vòng lặp xử lý theo dòng tránh phải đọc tất cả nội dung vào một chuỗi lớn, nhưng tốc độ còn phụ thuộc ổ đĩa, bộ đệm hệ điều hành và cách mã hóa ký tự.

### 12.2. Truy vấn cơ sở dữ liệu và lỗi N+1

Giả sử cần hiển thị tên tác giả của 1.000 bài viết. Một chương trình có thể duyệt 1.000 bài và **gọi một truy vấn riêng cho từng bài**. Về mặt cấu trúc, đó chỉ là một vòng `for`, nhưng trên thực tế có thể phát sinh **1.001 truy vấn** nếu tính cả truy vấn lấy danh sách bài viết ban đầu.

```text
Lấy danh sách 1.000 bài viết      -> 1 truy vấn
for mỗi bài:
    lấy tác giả của bài          -> 1 truy vấn mỗi bài
Tổng cộng                        -> 1.001 truy vấn
```

Một truy vấn `JOIN` hoặc truy vấn lấy tác giả theo nhóm có thể giảm số lượt trao đổi với cơ sở dữ liệu. Việc thay đổi cách lấy dữ liệu không nhất thiết thay đổi kết quả nghiệp vụ, nhưng có thể làm giảm đáng kể độ trễ do mạng và truy vấn.

Trong môi trường nhiều người dùng, việc cập nhật cùng bản ghi trong các vòng lặp khác nhau còn cần **transaction, khóa hoặc quy tắc kiểm soát đồng thời** nếu phải giữ bất biến. Thứ tự hai lệnh trong một chương trình **không tự bảo đảm** thứ tự và tính nguyên tử của những thao tác từ tiến trình khác.

### 12.3. Mạng, retry và vòng lặp có giới hạn

Một yêu cầu HTTP có thể lỗi tạm thời, trả trạng thái máy chủ bận hoặc hết thời gian chờ. Chương trình có thể chọn **thử lại**, nhưng không được thiết kế vòng lặp không có điều kiện dừng.

```text
max_attempts = 3
attempt = 0

while attempt < max_attempts:
    attempt = attempt + 1
    result = send_request()

    if result is successful:
        return result
    if result is permanent_failure:
        return error

return retry_exhausted
```

Đây là **giả mã** thể hiện luồng điều khiển, chưa phải chương trình mạng hoàn chỉnh. Hệ thống thực có thể thêm thời gian chờ, backoff, jitter, nhận diện mã lỗi được phép retry và công cụ hủy thao tác. Vòng lặp chỉ bảo đảm có **tối đa ba lần gọi** theo giả định mỗi lời gọi cuối cùng trả về hoặc timeout; nếu `send_request()` tự treo vô hạn thì cần thêm timeout ở mức gọi.

**Chú ý tác dụng phụ:** retry một thao tác như “tạo đơn hàng” có thể khiến tạo trùng nếu máy chủ đã xử lý xong nhưng phản hồi bị mất. Vì vậy, việc thêm vòng lặp retry phải đi kèm hợp đồng **idempotency** hoặc cơ chế tra cứu trạng thái khi thao tác không được phép lặp hiệu ứng.

### 12.4. Tuần tự trong mã và tính đồng thời ngoài hệ thống

Một luồng xử lý có thể thực hiện lệnh A trước lệnh B, nhưng những tác vụ chạy bất đồng bộ, luồng khác hoặc dịch vụ khác có thể hoàn thành theo thứ tự khác. Trong một chương trình `async`, việc tạo tác vụ không có nghĩa chờ tác vụ hoàn thành ngay tại dòng đó.

Ví dụ, nếu một ứng dụng khởi chạy hai yêu cầu mạng song song, thứ tự các dòng **khởi chạy** không nhất thiết là thứ tự **phản hồi**. Khi thuật toán cần một quan hệ thứ tự cụ thể, nó phải chờ kết quả, đồng bộ trạng thái hoặc thiết kế lại để thứ tự không ảnh hưởng tính đúng.

**Điều quan trọng:** ba cấu trúc điều khiển là nền tảng diễn tả thuật toán, nhưng việc hệ thống thực thi một cách an toàn còn phụ thuộc vào hợp đồng tài nguyên, lỗi và tính đồng thời.

## 13. Kiểm thử và truy vết luồng điều khiển

Một cách học hiệu quả là **vẽ bảng trạng thái theo từng bước**, rồi tạo test bao phủ các nhánh và trường hợp biên.

### 13.1. Kiểm thử ranh giới của lựa chọn

Với hàm `classify_score` ở trên, ít nhất nên kiểm tra:

| Giá trị | Kỳ vọng | Lý do |
| ---: | --- | --- |
| −1 | Lỗi đầu vào | Dưới giới hạn 0 |
| 0 | Chưa đạt | Biên hợp lệ dưới |
| 49 | Chưa đạt | Ngay dưới mức Đạt |
| 50 | Đạt | Ngay tại ngưỡng |
| 69 | Đạt | Ngay dưới mức Khá |
| 70 | Khá | Ngay tại ngưỡng |
| 84 | Khá | Ngay dưới mức Giỏi |
| 85 | Giỏi | Ngay tại ngưỡng |
| 100 | Giỏi | Biên hợp lệ trên |
| 101 | Lỗi đầu vào | Vượt giới hạn |

Các ca này giúp phát hiện lỗi khi dùng `>` thay `>=` và khi sắp xếp thứ tự nhánh sai.

### 13.2. Kiểm thử lặp

Với hàm tính tổng hoặc hàm xử lý danh sách, cần xét:

- **0 phần tử:** vòng lặp không chạy; kết quả khởi tạo có hợp lý không?
- **1 phần tử:** có bỏ sót lượt đầu hoặc lượt cuối không?
- **Nhiều phần tử:** trạng thái tích lũy có cập nhật đúng sau mỗi lượt không?
- **Dữ liệu trùng:** có vô tình loại phần tử hoặc đếm hai lần trái đặc tả không?
- **Dữ liệu sát giới hạn:** có vượt chỉ số hoặc tràn kiểu số không?
- **Đầu vào lỗi:** xử lý rõ ràng hay treo trong vòng lặp?

Một số thuộc tính kiểm tra được với tổng số nguyên:

\[
\operatorname{sum}([])=0,
\]

\[
\operatorname{sum}(A+[x])=\operatorname{sum}(A)+x.
\]

Thuộc tính thứ hai cho thấy việc thêm một phần tử cuối danh sách phải làm tổng tăng đúng bằng giá trị đó. Ta có thể kiểm thử trên nhiều danh sách khác nhau mà không cần tính trước từng kết quả bằng tay.

### 13.3. Một ví dụ truy vết vòng `while`

Xét giả mã:

```text
i = 0
sum = 0
while i < 4:
    sum = sum + i
    i = i + 1
```

Bảng trạng thái:

| Trước lượt | `i` | `sum` trước | `sum` sau | `i` sau |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 0 | 1 |
| 2 | 1 | 0 | 1 | 2 |
| 3 | 2 | 1 | 3 | 3 |
| 4 | 3 | 3 | 6 | 4 |

Khi `i=4`, điều kiện `i<4` sai nên kết thúc, `sum=6`. Vòng lặp này tính `0+1+2+3`; nếu lầm tưởng đang cộng tới số 4 thì đó là lỗi **phát biểu phạm vi** hoặc **điều kiện biên**.

### 13.4. Bao phủ nhánh không đồng nghĩa chứng minh đúng

Kiểm thử khiến cả nhánh `if` và `else` được chạy giúp phát hiện lỗi ở những đường thực thi khác nhau. Tuy nhiên, việc **bao phủ 100% nhánh** không đảm bảo mọi kết hợp giá trị hoặc mọi thứ tự sự kiện đã được kiểm chứng. Phải đối chiếu với đặc tả, bất biến, trường hợp biên và giả định môi trường.

## 14. Bài tập thực hành

Hãy tự giải trước khi xem phần gợi ý. Mỗi bài cần nêu đầu vào hợp lệ, kết quả mong muốn, cấu trúc điều khiển được chọn và ít nhất một trường hợp biên.

**Bài 1 — Tuần tự.** Bắt đầu `x=4`, thực hiện lần lượt `x=x+3` và `x=x*2`. Kết quả là bao nhiêu? Nếu đảo thứ tự, kết quả thay đổi thế nào?

**Bài 2 — Ngưỡng.** Viết hàm `shipping_fee(subtotal)`: phí là 0 nếu `subtotal>=200000`, ngược lại là 30000. Đầu vào là số nguyên không âm; đầu vào âm phải báo lỗi. Kiểm tra ở 199999, 200000 và 200001.

**Bài 3 — Điều kiện ghép.** Một học viên được dự kiểm tra khi đã đăng nhập **và** có quyền truy cập khóa. Viết biểu thức Boolean, giải thích vì sao `or` là không đúng.

**Bài 4 — Tích lũy.** Mô phỏng từng bước:

```python
values = [2, 4, 1]
total = 0
for x in values:
    total += x * 2
```

Hỏi `total` cuối cùng là bao nhiêu? Nếu `values=[]` thì sao?

**Bài 5 — Vòng `while`.** Một vòng lặp bắt đầu `i=1` và mỗi lượt nhân `i` với 2 cho tới khi `i>=20`. Liệt kê các giá trị `i` sau mỗi lượt; chứng minh nó kết thúc.

**Bài 6 — Sửa lỗi chỉ số.** Chương trình duyệt mảng `[5, 10, 15]` bằng `for i in range(len(a)+1)` rồi truy cập `a[i]`. Chỉ rõ lỗi và nêu hai cách sửa phù hợp.

**Bài 7 — Bất biến.** Viết bất biến cho thuật toán tính tổng từ 1 đến `n` ở mục 6. Giải thích điều gì đúng khi vòng lặp kết thúc.

**Bài 8 — Phân loại.** Một hệ thống có hai cảnh báo độc lập: nhiệt độ `>=38` và độ ẩm `>=85`. Tại sao dùng `if ... elif ...` là sai khi cả hai cùng cao?

**Bài 9 — Đếm yêu cầu.** Với dữ liệu mẫu trong mục 7, tính `total`, `success`, `errors`, `slow_success` và `average_success_ms`. Nếu danh sách rỗng, hàm trả gì?

**Bài 10 — Độ phức tạp.** So sánh số phép so sánh cặp trong cách duyệt hai vòng ở mục 9 với `n=5`. Khi `n` tăng gấp đôi và lớn, số phép so sánh tăng xấp xỉ theo tỷ lệ nào?

**Bài 11 — Retry.** Viết giả mã gọi lại một yêu cầu tối đa ba lần khi lỗi tạm thời. Trình bày điều kiện dừng và một rủi ro nếu yêu cầu tạo dữ liệu có thể được máy chủ thực thi nhiều lần.

### Gợi ý và đáp án

**Bài 1.** Thứ tự ban đầu: `(4+3)*2=14`. Đảo thứ tự: `4*2+3=11`. Việc cập nhật biến có tính thứ tự.

**Bài 2.**

```python
def shipping_fee(subtotal: int) -> int:
    if subtotal < 0:
        raise ValueError("Tổng tiền không được âm")
    return 0 if subtotal >= 200_000 else 30_000
```

Kết quả ở 199999, 200000, 200001 lần lượt là **30000, 0, 0**.

**Bài 3.** `is_logged_in and has_course_access`. Dùng `or` cho phép người không đăng nhập nhưng có quyền, hoặc đã đăng nhập nhưng không có quyền, đi qua cổng điều kiện.

**Bài 4.** Các giá trị `total` sau từng lượt là `4,12,14`, nên cuối cùng **14**. Với mảng rỗng, không có lượt nào; kết quả là **0**.

**Bài 5.** Từ 1, các giá trị sau lượt lần lượt là `2,4,8,16,32`. Vì mỗi lượt nhân 2 với `i>0`, sau hữu hạn lượt sẽ đạt `i>=20`; với phạm vi này, vòng dừng ở 32. Có thể dùng đại lượng đếm số mốc nhân đôi còn lại hoặc suy luận bằng `i=2^k`.

**Bài 6.** `range(len(a)+1)` sinh chỉ số `len(a)=3`, ngoài phạm vi `0,1,2`. Sửa bằng `range(len(a))` hoặc duyệt trực tiếp `for value in a`.

**Bài 7.** Trước mỗi lượt, `total` bằng tổng các số từ 1 đến `i-1` và `1<=i<=n+1`. Khi dừng, `i=n+1` nên `total=n(n+1)/2`.

**Bài 8.** Chuỗi `if/elif` chỉ chọn một nhánh; hai cảnh báo có thể cùng đúng. Dùng **hai `if` độc lập**.

**Bài 9.** Kết quả **total = 5**, **success = 3**, **errors = 2**, **slow_success = 1**, **average_success_ms = 180.0**. Với danh sách rỗng, mọi bộ đếm bằng 0 và trung bình là `None`.

**Bài 10.** Với `n=5`, số cặp là `5*4/2=10`. Khi tăng `n` lên khoảng gấp đôi, với `n` lớn, chi phí `n(n-1)/2` tăng xấp xỉ **bốn lần**.

**Bài 11.** Khởi tạo `attempt=0`, lặp khi `attempt<3`; mỗi lượt tăng `attempt`, gọi dịch vụ và thoát nếu thành công hoặc lỗi vĩnh viễn. Nếu đã đủ ba lần mà chưa thành công thì trả lỗi retry. Một lệnh tạo đơn có thể đã thành công nhưng mất phản hồi, nên retry cần cơ chế idempotency để tránh tạo trùng.

## 15. Danh sách tự kiểm khi thiết kế luồng thuật toán

1. **Bài toán yêu cầu đầu vào và đầu ra gì?** Tôi đã nêu phạm vi hợp lệ, đơn vị và trường hợp lỗi chưa?
2. **Thứ tự bước có cần thiết không?** Có phép tính hoặc tác dụng phụ nào phụ thuộc kết quả trước đó không?
3. **Điều kiện được viết chính xác chưa?** Tôi đã kiểm tra `<` với `<=`, `>` với `>=` tại giá trị biên chưa?
4. **Các điều kiện loại trừ nhau hay độc lập?** Nên dùng `if/elif` hay nhiều `if`?
5. **Biểu thức Boolean có đúng ý nghĩa không?** Dấu ngoặc, `and`/`or` và đánh giá ngắn mạch đã được xét chưa?
6. **Vòng lặp chạy trên miền nào?** Có trường hợp 0 lượt, 1 lượt hoặc dữ liệu rỗng không?
7. **Điều gì bảo đảm vòng lặp tiến triển?** Mọi đường lặp đều cập nhật trạng thái cần thiết chứ?
8. **Có bất biến dễ phát biểu không?** Sau `k` lượt, những đại lượng nào phải đúng?
9. **Tất cả đường ra có thỏa hậu điều kiện không?** Kể cả `break`, `continue`, `return` và ngoại lệ?
10. **Chi phí có chấp nhận được không?** Đã xét vòng lặp lồng nhau, cấu trúc dữ liệu, truy vấn và lời gọi mạng chưa?
11. **Môi trường có thể gây lỗi gì?** I/O, timeout, bộ đệm đầy, truy cập đồng thời, retry và tràn số?
12. **Đã thử trường hợp biên và phản ví dụ chưa?** Có bảng trạng thái hoặc test thể hiện cả những nhánh ít gặp không?

**Thực hiện tuần tự** xác định cách trạng thái biến đổi qua từng bước; **lựa chọn** biểu diễn những quyết định dựa trên điều kiện; **lặp** xử lý nhiều phần tử hoặc duy trì công việc đến khi đạt điều kiện dừng. Ba cấu trúc này đủ để diễn tả rất nhiều thuật toán cơ bản, nhưng một lời giải đáng tin còn cần **đặc tả rõ, bất biến phù hợp, lập luận kết thúc và đánh giá chi phí trong môi trường chạy thật**. Khi kết hợp những kỹ năng đó, ta có thể viết chương trình dễ hiểu, kiểm thử được và vận hành có dự đoán hơn.
