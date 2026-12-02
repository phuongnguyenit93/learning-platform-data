# Kiểu dữ liệu và vai trò của hệ thống kiểu

Một chương trình nhận hai giá trị `"12"` và `"3"` rồi thực hiện phép `+`. Kết quả là **15**, hay chuỗi **"123"**? Câu trả lời phụ thuộc vào **kiểu dữ liệu**, quy tắc của ngôn ngữ và phép toán được chọn.

Trong một ứng dụng khác, một hàm dự kiến nhận **mã người dùng** nhưng lại được truyền **số tiền**. Cả hai tình cờ là số nguyên nên chương trình có thể chạy mà vẫn sai nghiệp vụ. Ngược lại, một hệ thống kiểu được thiết kế phù hợp có thể phát hiện việc nhầm hai loại dữ liệu trước khi chương trình xử lý yêu cầu thực tế.

**Kiểu dữ liệu (data type)** cho biết một giá trị thuộc miền nào và có thể tham gia những thao tác nào với ngữ nghĩa gì. **Hệ thống kiểu (type system)** là tập quy tắc dùng để phân loại biểu thức, biến, hàm và các cách kết hợp chúng; hệ thống có thể hỗ trợ phát hiện thao tác không hợp lệ, định hướng cách chương trình được dịch hoặc thực thi, biểu đạt giao diện và giúp suy luận về tính đúng.

Trong chương *Ngôn ngữ lập trình* của nền tảng khoa học máy tính, chủ đề này kết nối biểu diễn thông tin, logic, đặc tả hàm, thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu. Bài học sẽ phân biệt **giá trị với biểu diễn**, **kiểu tĩnh với kiểu động**, **kiểu với hợp đồng nghiệp vụ**, đồng thời chỉ rõ những lỗi mà hệ thống kiểu có thể hoặc không thể loại trừ.

## 1. Kiểu dữ liệu là gì?

Xét ba giá trị:

```text
42
"42"
True
```

Trong một ngôn ngữ như Python, chúng lần lượt thuộc các kiểu `int`, `str` và `bool`. Chúng có thể hiển thị tương tự trong một số ngữ cảnh, nhưng không có cùng ý nghĩa:

- `42` là số nguyên, có thể dùng trong phép cộng số học.
- `"42"` là chuỗi hai ký tự, có thể ghép với chuỗi khác.
- `True` là giá trị logic; dù `bool` trong Python là lớp con của `int` vì lý do ngôn ngữ và lịch sử, khi mô hình hóa nghiệp vụ, **sự thật/giả** không nên bị đánh đồng với số lượng.

Một cách mô tả khái niệm:

\[
\text{Kiểu} \approx \text{miền giá trị} + \text{các thao tác có nghĩa} + \text{quy tắc sử dụng}.
\]

Ví dụ với kiểu Boolean:

\[
\mathrm{Bool}=\{\mathrm{false},\mathrm{true}\}.
\]

Các phép `NOT`, `AND` và `OR` được xác định theo logic Boolean. Phép “lấy căn bậc hai của `true`” không có ý nghĩa trong mô hình Boolean thông thường, dù một ngôn ngữ cụ thể có thể cho phép đổi Boolean sang số.

### Kiểu không chỉ là kích thước byte

Hai giá trị có thể cùng được lưu bằng 32 bit nhưng vẫn có **ngữ nghĩa khác nhau**: một bên là số nguyên có dấu, bên kia là mã màu RGBA hoặc tập cờ bit. Ngược lại, cùng một kiểu khái niệm `Integer` có thể được biểu diễn bằng 32 bit, 64 bit hoặc số bit tùy ý.

Vì vậy, cần phân biệt:

1. **Giá trị trừu tượng:** số 42, chuỗi `"42"`, thời điểm, mã định danh.
2. **Kiểu và quy tắc thao tác:** phép cộng, ghép chuỗi, so sánh, tra cứu.
3. **Biểu diễn trên máy:** các bit, địa chỉ, object header, con trỏ hoặc cấu trúc dữ liệu.

Một hệ thống kiểu hữu ích giúp người lập trình thao tác ở tầng **ý nghĩa** mà không phải tự diễn giải mọi dãy bit theo từng bước.

### Kiểu và miền hợp lệ của nghiệp vụ

Kiểu `int` bao gồm cả số âm trong nhiều ngôn ngữ. Nhưng nếu `quantity` là số lượng mặt hàng, điều kiện đúng còn có thể là:

\[
\mathrm{quantity}\in\mathbb Z,\qquad \mathrm{quantity}\ge0.
\]

Điều kiện `quantity >= 0` **không tự được bảo đảm** chỉ vì khai báo `quantity: int`. Muốn bảo vệ miền này, ta cần kiểm tra đầu vào, kiểu ràng buộc mạnh hơn hoặc cơ chế chứng minh phù hợp.

**Thông điệp cốt lõi:** kiểu dữ liệu giúp xác định **những lớp giá trị và thao tác có thể diễn tả**, nhưng không mặc nhiên bao trọn mọi quy tắc nghiệp vụ.

## 2. Những nhóm kiểu dữ liệu thường gặp

Không có bảng phân loại duy nhất cho mọi ngôn ngữ, nhưng một số nhóm xuất hiện rất thường xuyên.

| Nhóm | Ví dụ | Ý nghĩa chính |
| --- | --- | --- |
| Số nguyên | `int`, `int32`, `uint64`, `BigInt` | Đếm, chỉ số, số lượng và số học nguyên |
| Số thực gần đúng | `float`, `double` | Phép tính xấp xỉ và các đại lượng liên tục |
| Số thập phân | `Decimal` hoặc `DECIMAL(p,s)` | Giá trị thập phân có ngữ nghĩa/độ chính xác được quy định |
| Boolean | `bool`, `boolean` | Điều kiện đúng/sai |
| Ký tự và chuỗi | `char`, `string`, `str` | Văn bản và dữ liệu ký tự |
| Dãy / mảng | `Array[T]`, `list[T]` | Nhiều phần tử có thứ tự |
| Bản ghi / struct | `Record`, `struct`, `dataclass` | Gom các trường có ý nghĩa khác nhau |
| Tập và ánh xạ | `Set[T]`, `Map[K,V]` | Phần tử phân biệt hoặc tra cứu theo khóa |
| Kiểu liệt kê | `enum` | Một tập các trường hợp có tên |
| Hàm | `(A) -> B` | Giá trị gọi được nhận đầu vào `A` và trả `B` |
| Kiểu tùy chọn/kết quả | `Option[T]`, `Result[T,E]` | Biểu đạt có/không có giá trị, thành công/thất bại |

Các kiểu phía trên có thể là **kiểu dựng sẵn**, kiểu thư viện hoặc kiểu do người lập trình định nghĩa, tùy ngôn ngữ.

### Kiểu nguyên thủy và kiểu tổng hợp

Trong nhiều ngôn ngữ, kiểu như số nguyên hoặc Boolean được xem là **nguyên thủy (primitive)**. Kiểu **tổng hợp (composite)** kết hợp các thành phần khác, chẳng hạn:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: float
    y: float


p = Point(2.0, 3.0)
```

`Point` là một kiểu dữ liệu mô tả điểm phẳng có hai tọa độ. Tùy đặc tả, ta có thể bổ sung thao tác tính khoảng cách, cộng vector hoặc kiểm tra tọa độ hữu hạn. Cờ `frozen=True` của `dataclass` ngăn việc gán lại các trường theo cách thông thường nhưng **không chứng minh mọi đối tượng lồng bên trong đều bất biến** nếu các trường chứa cấu trúc có thể thay đổi.

### Kiểu có tham số

`list[int]` mô tả một danh sách có các phần tử dự kiến là số nguyên; `dict[str, int]` mô tả ánh xạ từ chuỗi sang số nguyên trong hệ thống gợi ý kiểu Python.

```python
ages: dict[str, int] = {"Lan": 21, "Minh": 24}
scores: list[float] = [7.5, 8.25, 9.0]
```

Với Python thông thường, **annotation không tự kiểm tra mọi phần tử khi chạy**. Một công cụ kiểm tra kiểu tĩnh có thể phát hiện việc đưa chuỗi vào `list[int]` trong mã mà nó phân tích được, nhưng chương trình runtime vẫn có thể bị truyền dữ liệu sai nếu không kiểm tra thích hợp.

## 3. Giá trị, biến, biểu thức và kiểu có quan hệ thế nào?

Trong một ngôn ngữ lập trình, ta viết các **biểu thức** để tạo hoặc tính giá trị và dùng **biến/tên** để tham chiếu tới giá trị hoặc vùng lưu trữ.

```python
x = 10
y = 20
z = x + y
```

Ở đây:

- `10` và `20` là literal số nguyên.
- `x` và `y` là tên.
- `x + y` là biểu thức.
- `z` nhận giá trị 30 sau khi thực thi.

Trong Python, kiểu của **đối tượng giá trị tại runtime** rất quan trọng, và một tên có thể được gán lại để tham chiếu tới đối tượng kiểu khác:

```python
value = 10
value = "mười"
```

Trong Java, một biến cục bộ khai báo `int value` có **kiểu tĩnh** được ràng buộc bởi ngôn ngữ; không thể gán chuỗi tùy ý cho biến ấy:

```java
int value = 10;
// value = "mười";  // Lỗi biên dịch vì không tương thích kiểu.
```

### Kiểu của biểu thức

Một hệ thống kiểu có thể gán kiểu cho biểu thức dựa trên **kiểu các thành phần** và quy tắc của toán tử. Ví dụ trong một ngôn ngữ với phép cộng nguyên:

\[
\frac{\Gamma\vdash e_1:\mathrm{Int}
\qquad\Gamma\vdash e_2:\mathrm{Int}}
{\Gamma\vdash e_1+e_2:\mathrm{Int}}.
\]

Ký hiệu `\Gamma` là môi trường chứa thông tin kiểu về các tên đang sử dụng; `\Gamma \vdash e:T` nghĩa là “trong môi trường `\Gamma`, biểu thức `e` được xem có kiểu `T`”.

Quy tắc trên phát biểu rằng hai biểu thức nguyên có thể được cộng để tạo biểu thức nguyên trong **mô hình ngôn ngữ đã chọn**. Nó **không** bảo đảm tổng nằm trong miền kiểu nguyên hữu hạn của máy nếu ngôn ngữ có nguy cơ tràn.

Tương tự, một hệ thống kiểu thường có quy tắc:

\[
\frac{\Gamma\vdash condition:\mathrm{Bool}}
{\text{có thể dùng }condition\text{ làm điều kiện rẽ nhánh}}.
\]

Nhưng không phải mọi ngôn ngữ đều yêu cầu một điều kiện có kiểu Boolean rõ ràng. Trong Python, điều kiện `if` sử dụng quy tắc **truthiness**; ví dụ danh sách rỗng được xem là false, danh sách không rỗng được xem là true. Điều đó thuộc ngữ nghĩa Python, không phải định luật chung cho mọi ngôn ngữ.

## 4. Hệ thống kiểu làm gì cho chương trình?

Một **hệ thống kiểu** là các quy tắc cho biết biểu thức và thao tác được sử dụng hợp lệ trong mô hình ngôn ngữ nào. Tùy ngôn ngữ, các quy tắc có thể được áp dụng **trước khi chạy, trong lúc chạy hoặc kết hợp cả hai**.

### Vai trò 1 — Phát hiện sớm một lớp thao tác sai

```typescript
function double(value: number): number {
  return value * 2;
}

double(5);       // Hợp lệ theo kiểm tra kiểu.
// double("5");  // Công cụ kiểm tra TypeScript báo lỗi.
```

TypeScript có thể cảnh báo tại thời điểm kiểm tra kiểu vì chuỗi không phù hợp tham số `number`. Nếu mã được chuyển sang JavaScript và chạy trong môi trường nhận dữ liệu không đáng tin, **type annotations không tồn tại như bộ lọc đầu vào runtime tự động**; chương trình vẫn cần kiểm tra các giá trị tới từ ngoài.

### Vai trò 2 — Mô tả kỳ vọng của giao diện

Một hàm khai báo:

```python
def format_temperature(celsius: float) -> str:
    return f"{celsius:.1f} °C"
```

giúp người đọc biết đầu vào dự kiến là giá trị số và đầu ra là chuỗi. Đây là tài liệu có cấu trúc mà IDE, công cụ kiểm tra kiểu và công cụ tự hoàn thành có thể sử dụng.

### Vai trò 3 — Hỗ trợ suy luận tính đúng

Nếu chương trình đã được kiểm tra rằng hàm `render` trả `str` và `send` chấp nhận `str`, ta có thể loại bỏ một số trường hợp truyền nhầm kiểu trong những vùng mã được kiểm tra đầy đủ.

Tuy nhiên, hệ thống kiểu **không tự chứng minh** rằng chuỗi render có đúng nội dung hay địa chỉ nhận thông điệp chính xác. Đó là phần của **hợp đồng hành vi và tính đúng nghiệp vụ**.

### Vai trò 4 — Hỗ trợ biểu diễn và tối ưu

Trong những ngôn ngữ biên dịch, thông tin kiểu có thể giúp chọn lệnh máy, kích thước dữ liệu, layout, cách truyền tham số và các phép biến đổi tối ưu.

Ví dụ, phép cộng hai số nguyên có độ rộng cố định có thể dùng một phép toán CPU khác cách cộng hai đối tượng số nguyên tùy ý. Nhưng **kiểu không đủ để suy ra toàn bộ hiệu năng**: cache, allocator, trình biên dịch, I/O và thuật toán vẫn ảnh hưởng lớn.

### Hệ thống kiểu không phải bộ chứng minh mọi thứ

| Lỗi | Hệ thống kiểu phổ thông có thể bắt? | Cần thêm điều gì? |
| --- | --- | --- |
| Truyền chuỗi vào hàm chỉ chấp nhận số nguyên | Thường có, nếu mã được kiểm tra tĩnh và không bỏ qua quy tắc | Kiểm tra tại biên khi dữ liệu tới từ ngoài |
| Truy cập giá trị khi có thể là `None`/`null` | Có thể, nếu kiểu và cơ chế kiểm tra null phù hợp | Phân nhánh xử lý khi thiếu |
| Số lượng âm dù khai báo `int` | Không từ kiểu `int` thông thường | Validation, kiểu ràng buộc hoặc chứng minh |
| Chia cho số 0 | Không được loại trừ chỉ từ kiểu `float`/`int` | Tiền điều kiện hoặc kiểm tra mẫu số |
| Vòng lặp vô hạn | Thông thường không | Lập luận tính kết thúc, giới hạn hoặc công cụ xác minh |
| Truy vấn đúng dữ liệu người dùng | Không | Phân quyền, kiểm thử và đặc tả nghiệp vụ |
| Tràn `int32` | Tùy ngôn ngữ, nhưng không chỉ nhờ biết hai toán hạng là `int32` | Kiểm tra tràn, kiểu rộng hoặc phân tích miền |

**Kết luận:** kiểu là một lớp bảo vệ và một ngôn ngữ diễn đạt hợp đồng hữu ích, chứ không phải thay thế cho kiểm thử, bảo mật, xác thực dữ liệu và chứng minh thuật toán.

## 5. Kiểm tra kiểu tĩnh và kiểm tra kiểu động

Một trong những trục phân biệt quan trọng nhất giữa các ngôn ngữ là **thời điểm và cách quy tắc kiểu được kiểm tra**.

**Kiểm tra kiểu tĩnh (static type checking)** phân tích chương trình trước khi nó thực thi, dựa trên khai báo, suy luận hoặc ràng buộc đã biết. **Kiểm tra kiểu động (dynamic type checking)** kiểm tra một số ràng buộc khi chương trình thao tác trên các giá trị cụ thể ở runtime.

### Ví dụ kiểm tra tĩnh trong Java

```java
static int add(int a, int b) {
    return a + b;
}

int answer = add(2, 3);       // Hợp lệ.
// int bad = add("2", 3);      // Không hợp lệ về kiểu.
```

Lỗi truyền chuỗi thay số nguyên có thể được phát hiện **trước khi chạy chương trình**. Tuy nhiên, `int` trong Java có độ rộng cố định và phép cộng có thể tràn theo ngữ nghĩa đã xác định; kiểu tĩnh không mặc định loại trừ tràn.

### Ví dụ kiểm tra động trong Python

```python
def add(a, b):
    return a + b


print(add(2, 3))         # 5
print(add("2", "3"))     # "23"

try:
    print(add("2", 3))
except TypeError:
    print("Không thể cộng hai giá trị này theo quy tắc Python")
```

Hàm `add` không cố định kiểu tham số ở mức khai báo, nhưng khi `a + b` được thực thi, Python áp dụng quy tắc phép cộng của các đối tượng thực tế. Không phải mọi tổ hợp kiểu đều hợp lệ.

### Python có type hints: kết hợp được cả hai góc nhìn

```python
def add_numbers(a: int, b: int) -> int:
    return a + b


print(add_numbers(2, 3))       # 5
# Công cụ kiểm tra kiểu tĩnh có thể báo lỗi ở dòng sau:
print(add_numbers("2", 3))     # Khi thực thi: TypeError
```

Annotation hỗ trợ các công cụ như mypy hoặc Pyright khi được dùng và cấu hình phù hợp; **Python không tự từ chối lời gọi chỉ vì annotation khác kiểu tại thời điểm gọi**. Trong ví dụ, lỗi runtime thực tế phát sinh khi thực hiện phép cộng `str + int`.

### Biên dịch hay thông dịch là trục khác

Không nên đồng nhất:

- **Kiểu tĩnh** với “luôn biên dịch thành mã máy”.
- **Kiểu động** với “luôn thực thi bằng trình thông dịch”.

Một ngôn ngữ có thể biên dịch thành bytecode, dịch từng phần vào runtime hoặc dùng JIT, bất kể chính sách kiểu. **TypeScript** kiểm tra kiểu tĩnh rồi tạo JavaScript có hệ thống kiểu runtime khác; **Python** có thể được phân tích tĩnh bằng công cụ ngoài; **Java** biên dịch bytecode nhưng vẫn thực hiện kiểm tra kiểu/runtime check cho nhiều thao tác.

### Bảng phân biệt

| Đặc điểm | Kiểm tra tĩnh | Kiểm tra động |
| --- | --- | --- |
| Thời điểm chính | Trước khi chạy đoạn mã đang xét | Khi thao tác trên giá trị trong lúc chạy |
| Thông tin sẵn có | Khai báo, suy luận, cấu trúc biểu thức | Giá trị và kiểu thực tế |
| Ưu thế | Phát hiện sớm nhiều lỗi, hỗ trợ IDE và tái cấu trúc | Linh hoạt khi mã thao tác nhiều dạng dữ liệu |
| Giới hạn | Không biết hết dữ liệu thực tế, có thể chấp nhận chương trình sai nghiệp vụ | Một nhánh lỗi có thể chỉ xuất hiện khi được thực thi |
| Có thể kết hợp không? | Có | Có |

**Không có bảo đảm “ngôn ngữ kiểu tĩnh thì không có lỗi runtime”**. Truy cập chỉ số ngoài mảng, chia cho 0, lỗi tệp, ngoại lệ mạng và lỗi logic vẫn có thể xảy ra.

## 6. “Strong typing”, “weak typing” và sự nhập nhằng thuật ngữ

Các thuật ngữ **kiểu mạnh (strong typing)** và **kiểu yếu (weak typing)** thường được dùng, nhưng **không có một định nghĩa duy nhất được mọi tài liệu và cộng đồng áp dụng nhất quán**.

Có người dùng “kiểu mạnh” để chỉ ngôn ngữ **không ngầm đổi giữa những kiểu ít liên quan**; người khác nhấn mạnh khả năng ngăn thao tác vượt khỏi kiểu được khai báo, an toàn bộ nhớ hoặc tính nhất quán ngữ nghĩa.

Vì vậy, thay vì gắn nhãn đơn giản, hãy hỏi những câu cụ thể:

1. Ngôn ngữ có **chuyển kiểu ngầm định** không? Khi nào?
2. Có được **diễn giải lại bit** hoặc ép kiểu không kiểm tra không?
3. Kiểm tra kiểu diễn ra **trước hay trong khi chạy**?
4. Có khả năng **bỏ qua hệ thống kiểu**, chẳng hạn qua unsafe cast hoặc ffi không?
5. Khi thao tác không hợp lệ, ngôn ngữ báo lỗi, đổi kiểu hay có hành vi khác?

### Ví dụ JavaScript với toán tử `+`

```javascript
console.log(2 + 3);       // 5
console.log("2" + 3);     // "23"
console.log("2" - 1);     // 1
```

Trong JavaScript, các toán tử có quy tắc chuyển đổi khác nhau: `+` có thể ghép chuỗi, còn `-` cố gắng chuyển toán hạng sang số theo quy tắc của ngôn ngữ. Điều này không làm JavaScript thành “ngôn ngữ không có kiểu”; kiểu và phép chuyển kiểu vẫn được xác định rõ trong ngữ nghĩa ECMAScript.

### Chuyển kiểu tường minh

```python
raw_quantity = "12"
quantity = int(raw_quantity)
total = quantity * 3

print(total)  # 36
```

Phép `int("12")` ở đây thể hiện quyết định của lập trình viên rằng dữ liệu chuỗi phải được diễn giải là số nguyên. Nếu đầu vào là `"mười hai"`, việc chuyển đổi không thành công và phát sinh `ValueError`.

**Điều cần nhớ:** nên diễn đạt chính xác “ngôn ngữ có chuyển kiểu ngầm từ chuỗi sang số trong phép toán X” thay vì chỉ dựa vào nhãn “mạnh/yếu” khó so sánh.

## 7. Ép kiểu, chuyển kiểu và lỗi mất thông tin

Một phép chuyển kiểu không phải lúc nào cũng giữ nguyên giá trị toán học hoặc ngữ nghĩa.

### Từ chuỗi sang số

```python
print(int("0042"))   # 42
print(float("0.5"))  # 0.5
```

Đầu vào `"0042"` có bốn ký tự, nhưng số nguyên 42 không còn thông tin về **các số 0 dẫn đầu**. Với mã bưu chính, mã hàng hoặc mã tài khoản, việc đổi sang số nguyên có thể là **lỗi thiết kế** vì đây là định danh chứ không phải đại lượng số học.

### Từ số thực sang số nguyên

```python
print(int(3.9))     # 3
print(int(-3.9))    # -3
```

Trong Python, `int` từ số thực hữu hạn thường cắt phần thập phân **về 0**, không làm tròn tới số nguyên gần nhất. Điều này khác `math.floor` đối với số âm.

### Từ số nguyên lớn sang dấu phẩy động

```python
x = 2**53 + 1
y = float(x)

print(x)           # 9007199254740993
print(y)           # 9007199254740992.0 trên binary64 phổ biến
print(int(y) == x) # False
```

Số thực binary64 có **53 bit độ chính xác có hiệu lực**, nên không thể biểu diễn chính xác mọi số nguyên lớn. Ép kiểu không báo lỗi không đồng nghĩa **không mất thông tin**.

### Ép kiểu trong C cần thận trọng

```c
double value = 3.9;
int result = (int)value;  /* 3 nếu kết quả trong miền int */
```

Trong C, chuyển từ số thực sang số nguyên **cắt phần phân số về 0** nếu phần nguyên có thể biểu diễn trong kiểu đích. Nếu giá trị vượt miền đích hoặc là NaN/infinity, hành vi không được bảo đảm như phép cắt đơn giản; không thể dùng cast để xử lý mọi đầu vào tùy ý.

### Phép cast không làm một giá trị sai trở thành đúng

Một chương trình nhận số tiền ở **đơn vị đồng** nhưng API chờ **đơn vị nhỏ nhất** có thể dùng cùng kiểu `int`; ép kiểu `int(...)` không sửa được lỗi đơn vị. Cần quy tắc chuyển đổi và làm tròn dựa trên **ý nghĩa** của dữ liệu.

## 8. Suy luận kiểu và khai báo kiểu

**Suy luận kiểu (type inference)** là việc hệ thống xác định một số kiểu từ ngữ cảnh mà người viết không phải ghi mọi kiểu một cách tường minh.

Trong TypeScript:

```typescript
let score = 10;          // Suy luận kiểu number.
score = 20;              // Hợp lệ.
// score = "twenty";     // Lỗi kiểm tra kiểu.

const message = "done";  // Có thể có kiểu literal "done" theo ngữ cảnh.
```

Trong Java:

```java
var count = 10;          // Suy luận kiểu tĩnh int cho biến cục bộ.
count = 20;
// count = "twenty";     // Không hợp lệ.
```

`var` trong Java không có nghĩa biến trở thành biến **kiểu động**; kiểu vẫn được xác định tĩnh từ biểu thức khởi tạo, theo những giới hạn của cú pháp `var`.

### Suy luận không đồng nghĩa chạy kiểm tra với giá trị thực

TypeScript có thể suy luận `number` từ `let score = 10` trước khi thực thi. Nhưng nếu một hàm nhận dữ liệu JSON từ mạng, hệ thống không thể bảo đảm nội dung JSON đúng chỉ bằng việc người lập trình chú thích kiểu:

```typescript
type User = { id: number; name: string };

const raw: unknown = JSON.parse('{"id": "not-a-number", "name": "Lan"}');
// Không thể dùng raw như User nếu chưa kiểm tra hoặc chứng minh.
```

Kiểu `unknown` buộc người lập trình **thu hẹp hoặc xác thực** trước khi truy cập theo kiểu cụ thể trong TypeScript. Dùng assertion để bảo TypeScript tin dữ liệu là `User` mà không kiểm tra có thể che giấu lỗi.

### Khi nào nên ghi kiểu tường minh?

Suy luận rất hữu ích cho biến cục bộ rõ ràng, nhưng annotation công khai thường giúp:

- Người dùng API biết hợp đồng mà không cần đọc cài đặt.
- Công cụ kiểm tra kiểu phát hiện thay đổi trái ý định.
- Ranh giới giữa module ổn định hơn khi phần thân hàm được refactor.
- Trường hợp kiểu không rõ hoặc có nhiều dạng giá trị được mô tả đầy đủ.

Không nên viết annotation dài ở mọi biến chỉ để “trông nghiêm ngặt”; mục tiêu là **biểu đạt đúng dự định** và giảm việc phải đoán.

## 9. Kiểu theo tên và kiểu theo cấu trúc

Giả sử hai bản ghi đều có các trường `x` và `y` thuộc kiểu số. Chúng có được coi là cùng loại giá trị không? Câu trả lời phụ thuộc **quy tắc tương thích kiểu** của ngôn ngữ.

### Nominal typing — kiểu theo tên/khai báo

Trong mô hình **nominal**, mối quan hệ kiểu dựa trên danh tính của kiểu được khai báo hoặc các quan hệ kế thừa/triển khai công bố.

Ví dụ Java:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

final class Size {
    final int x;
    final int y;

    Size(int x, int y) {
        this.x = x;
        this.y = y;
    }
}
```

`Point` và `Size` có trường giống nhau nhưng **không phải cùng kiểu Java**. Việc dùng một đối tượng `Size` ở nơi cần `Point` không tự hợp lệ chỉ vì hình dạng trường giống nhau.

Điều này hữu ích khi **hai khái niệm có hình dạng giống nhưng ý nghĩa khác nhau**, ví dụ điểm tọa độ và kích thước.

### Structural typing — kiểu theo cấu trúc

Trong mô hình **structural**, một giá trị tương thích khi nó có những thành phần mà ngữ cảnh cần, theo các quy tắc chi tiết của hệ thống kiểu.

Ví dụ TypeScript:

```typescript
type HasXY = {
  x: number;
  y: number;
};

type Point = { x: number; y: number; label: string };

function lengthFromOrigin(p: HasXY): number {
  return Math.hypot(p.x, p.y);
}

const point: Point = { x: 3, y: 4, label: "A" };
console.log(lengthFromOrigin(point)); // 5
```

`Point` có nhiều trường hơn `HasXY`, nhưng vẫn cung cấp đủ những trường mà hàm cần. Đây là một ví dụ **tương thích cấu trúc**; TypeScript còn có các quy tắc cụ thể như **excess property checking** đối với object literal mới, nên không được suy thành “mọi object có thêm trường đều hợp lệ trong mọi cú pháp”.

### Python Protocol

```python
from typing import Protocol


class HasArea(Protocol):
    def area(self) -> float: ...


def report_area(shape: HasArea) -> str:
    return f"{shape.area():.2f}"


class Rectangle:
    def __init__(self, width: float, height: float):
        self.width = width
        self.height = height

    def area(self) -> float:
        return self.width * self.height


print(report_area(Rectangle(3.0, 4.0)))  # "12.00"
```

`Rectangle` không nhất thiết phải kế thừa `HasArea` để **trình kiểm tra kiểu tĩnh hỗ trợ Protocol** coi nó tương thích. Nhưng `Protocol` không chứng minh rằng diện tích là số không âm hoặc đúng theo hình học; nó chỉ biểu đạt yêu cầu cấu trúc ở mức kiểu.

### Khi nào chọn cách nhìn nào?

| Nhu cầu | Quan hệ kiểu đáng cân nhắc |
| --- | --- |
| Hai khái niệm trông giống nhưng không được nhầm | Nominal/newtype hoặc kiểu miền riêng |
| Hàm chỉ cần một tập thao tác nhỏ | Structural interface/Protocol |
| API công khai cần hợp đồng chặt chẽ | Kiểu được đặt tên cùng đặc tả hành vi |
| Tương thích với đối tượng từ nhiều thư viện | Structural typing có thể giảm phụ thuộc danh tính lớp |

**Hệ thống kiểu theo tên hay cấu trúc** nói về **quy tắc tương thích**, không quyết định hoàn toàn thuật toán hay thời gian thực thi.

## 10. Subtyping và khả năng thay thế

Một kiểu `S` là **kiểu con (subtype)** của `T`, ký hiệu `S <: T`, nếu theo quan hệ được định nghĩa bởi hệ thống kiểu, một giá trị thuộc `S` có thể dùng ở nơi đòi `T` mà vẫn phù hợp các thao tác được phép.

Ví dụ một API xử lý đối tượng có thể vẽ:

```typescript
interface Drawable {
  draw(): void;
}

class Circle implements Drawable {
  draw(): void {
    console.log("Vẽ hình tròn");
  }
}

function render(item: Drawable): void {
  item.draw();
}

render(new Circle());
```

`render` chỉ cần biết giá trị cung cấp thao tác `draw`, không cần biết toàn bộ cách `Circle` lưu bán kính hoặc thực hiện đồ họa.

### Khả năng thay thế không dừng ở chữ ký

Trong thiết kế hướng đối tượng, tư tưởng **Liskov Substitution Principle (LSP)** nhấn mạnh rằng một cài đặt thay thế phải giữ những **hành vi mà người dùng kiểu cơ sở được quyền kỳ vọng**.

Giả sử giao diện `BankAccount.withdraw(amount)` cam kết: nếu số dư đủ và số tiền dương thì rút thành công, số dư giảm đúng `amount`. Một lớp con có chữ ký giống hệt nhưng **thỉnh thoảng tự trừ phí 10% mà không thông báo** không giữ được hợp đồng đó.

Vì vậy cần phân biệt:

- **Tương thích kiểu ở mức khai báo:** compiler/type checker chấp nhận việc truyền giá trị.
- **Tương thích hành vi:** tiền/hậu điều kiện, trạng thái, lỗi và hiệu ứng được bảo toàn.

Một hệ thống kiểu phổ thông có thể giúp phần thứ nhất, nhưng thường **không tự chứng minh đầy đủ phần thứ hai**.

### Kiểu con không đồng nghĩa kiểu dữ liệu “có nhiều trường hơn” trong mọi ngôn ngữ

Một số ngôn ngữ yêu cầu khai báo quan hệ `extends`/`implements`; một số dùng tương thích cấu trúc. Lại có các quy tắc cho **phương thức, trường có thể thay đổi, generic, overload và nullability**.

Do đó, không nên áp dụng một định luật “có đủ tên trường là kiểu con” cho mọi ngôn ngữ.

## 11. Đa hình và generic: một thuật toán dùng được cho nhiều kiểu

**Đa hình (polymorphism)** là khả năng một biểu thức, hàm hoặc giao diện làm việc với nhiều loại giá trị theo những quy tắc xác định.

Một số dạng thường gặp:

1. **Ad-hoc polymorphism:** một tên thao tác có nhiều cách hiện thực theo kiểu, như overload hoặc trait/typeclass.
2. **Subtype polymorphism:** xử lý các giá trị qua một giao diện/kiểu cơ sở.
3. **Parametric polymorphism:** viết một hàm hoặc cấu trúc tham số hóa bởi một hay nhiều kiểu.

### Generic giúp giữ quan hệ kiểu giữa đầu vào và đầu ra

```python
from typing import TypeVar

T = TypeVar("T")


def first(items: list[T]) -> T:
    if not items:
        raise ValueError("Danh sách rỗng")
    return items[0]
```

Một trình kiểm tra kiểu tĩnh hiểu rằng nếu `items` dự kiến là `list[str]`, kết quả dự kiến là `str`; nếu `items` là `list[int]`, kết quả dự kiến là `int`.

```python
names: list[str] = ["Lan", "Minh"]
first_name = first(names)  # Được suy luận là str khi kiểm tra kiểu.
```

Không phải viết một bản `first_int`, một bản `first_str` chỉ để giữ liên hệ kiểu.

### Kiểu tổng quát của phép đổi vị trí

```typescript
function pairSwap<A, B>(pair: [A, B]): [B, A] {
  return [pair[1], pair[0]];
}

const result = pairSwap([42, "hello"]);
// Kiểu suy luận theo ngữ cảnh generic: [string, number].
```

Hàm giữ được **quan hệ đầu ra đảo vị trí hai kiểu**, chứ không chỉ khai báo “nhận bất kỳ và trả bất kỳ”.

### Giới hạn kiểu tổng quát khi cần thao tác cụ thể

Một hàm generic muốn **sắp xếp** không thể mặc định mọi kiểu `T` đều có thứ tự so sánh thích hợp. Cần truyền bộ so sánh hoặc ràng buộc `T` bằng giao diện/trait có thao tác so sánh.

```python
from collections.abc import Callable


def sort_by_key(items: list[T], key: Callable[[T], int]) -> list[T]:
    return sorted(items, key=key)
```

Trong ví dụ này, hàm không cần biết bản thân `T` là số hay chuỗi; nó cần một `key` ánh xạ mỗi phần tử sang số nguyên để sắp. **Tính đúng của thứ tự** còn phụ thuộc `key` có phản ánh yêu cầu nghiệp vụ hay không.

### Generic không bảo đảm cùng một cách cài đặt máy

Một số ngôn ngữ/cơ chế generic có thể dùng **type erasure**, một số tạo phiên bản chuyên biệt cho kiểu cụ thể (*monomorphization*) hoặc dùng runtime metadata. Chi phí mã máy và runtime có thể khác, nhưng ý tưởng **một thuật toán dùng cho nhiều kiểu với các quan hệ kiểu được bảo toàn** vẫn giống nhau.

## 12. Variance: vì sao container có thể thay đổi cần quy tắc chặt?

**Variance** mô tả quan hệ kiểu con giữa các **kiểu có tham số**. Ví dụ, nếu `Dog` là kiểu con của `Animal` thì `List[Dog]` có phải kiểu con của `List[Animal]` không?

Nếu một danh sách có thể được **thêm phần tử mới**, việc cho phép thay thế không điều kiện có thể tạo lỗi:

```text
dogs: List[Dog]

Nếu cho dùng dogs như List[Animal],
người gọi có thể append(Cat) vào danh sách đó.

Nhưng dogs ban đầu được kỳ vọng chỉ chứa Dog.
```

Vấn đề là **khả năng ghi** làm thay đổi cách một container có thể được thay thế. Do đó nhiều hệ thống kiểu coi các collection mutable là **invariant** theo tham số kiểu, hoặc áp dụng những quy tắc kiểm tra đặc biệt.

### Dữ liệu chỉ đọc có thể linh hoạt hơn

Nếu một giao diện chỉ cho **đọc** `Animal` mà không thêm/xóa, việc cung cấp nguồn dữ liệu chỉ chứa `Dog` có thể an toàn về kiểu dưới các giả định phù hợp.

Ví dụ:

```python
from collections.abc import Sequence


class Animal:
    def speak(self) -> str:
        return "..."


class Dog(Animal):
    def speak(self) -> str:
        return "woof"


def hear_all(animals: Sequence[Animal]) -> list[str]:
    return [animal.speak() for animal in animals]


dogs: list[Dog] = [Dog(), Dog()]
print(hear_all(dogs))  # ['woof', 'woof']
```

Trong hệ thống type hints Python, `Sequence` là giao diện đọc có quy tắc covariance phù hợp; `list` mutable được xem là invariant khi kiểm tra quan hệ kiểu giữa các `list[T]`. Những quy tắc cụ thể thay đổi theo ngôn ngữ, không được suy rằng mọi generic container đều tự covariant.

### Quy tắc “đầu vào” và “đầu ra”

Một trực giác kinh điển:

- **Nhà cung cấp/producer** chỉ trả giá trị kiểu `T` có thể cho phép hiệp biến (*covariance*) trong những điều kiện phù hợp.
- **Bộ tiêu thụ/consumer** chỉ nhận giá trị kiểu `T` có thể cho phép phản biến (*contravariance*).
- **Container vừa đọc vừa ghi** thường cần hạn chế chặt hơn.

Đây là nguyên lý kiểu; để áp dụng đúng vào một API cụ thể còn phải kiểm tra **tính mutable, overload, kiểu tham số của hàm và quy tắc ngôn ngữ**.

## 13. Product type, sum type và cách mô hình hóa trạng thái

Hệ thống kiểu còn là **ngôn ngữ để thiết kế mô hình dữ liệu**, không chỉ công cụ bắt lỗi phép cộng.

### Product type: kết hợp nhiều thông tin

Kiểu bản ghi:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    user_id: int
    name: str
    active: bool
```

gồm ba thành phần. Ở mức toán học, nó gần với **tích Descartes**:

\[
\mathrm{User}\subseteq\mathrm{Int}\times\mathrm{String}\times\mathrm{Bool},
\]

với lưu ý ứng dụng có thể áp đặt thêm ràng buộc như `user_id>0` và tên không rỗng. Một `dataclass` thông thường không tự xác nhận các ràng buộc ấy.

### Sum type: một trong nhiều trường hợp khác nhau

Giả sử kết quả tìm người dùng có ba trạng thái:

1. Tìm thấy người dùng.
2. Không tìm thấy.
3. Hệ thống lưu trữ gặp lỗi.

Nếu chỉ trả một chuỗi `"error"` hoặc `None`, các trạng thái có thể bị trộn lẫn. Một **sum type / tagged union** biểu đạt rõ các trường hợp:

```typescript
type FindUserResult =
  | { kind: "found"; user: { id: number; name: string } }
  | { kind: "not_found" }
  | { kind: "storage_error"; message: string };

function displayResult(result: FindUserResult): string {
  switch (result.kind) {
    case "found":
      return result.user.name;
    case "not_found":
      return "Không tìm thấy";
    case "storage_error":
      return "Lỗi lưu trữ: " + result.message;
  }
}
```

Trường `kind` là **discriminant/tag** giúp type checker thu hẹp kiểu theo từng nhánh. Trong code TypeScript được kiểm tra đầy đủ, giá trị `result` ở nhánh `"found"` được hiểu có trường `user`; nhánh `"not_found"` không có trường ấy.

### Loại trừ trạng thái không hợp lệ bằng thiết kế kiểu

Một mô hình dễ sai:

```text
success: boolean
data: User | null
error: string | null
```

Nó cho phép nhiều tổ hợp khó hiểu, như `success=true` mà `data=null` và `error="timeout"`.

Sum type với các biến thể rõ ràng làm những tổ hợp mâu thuẫn **không xuất hiện trong kiểu dữ liệu hợp lệ đã mô tả**, nếu giá trị thật sự được tạo và kiểm tra theo kiểu. Điều đó giúp giảm số trường hợp mà phần mềm phải xử lý và làm trạng thái nghiệp vụ dễ suy luận hơn.

## 14. Nullability, Option và Result: biểu diễn vắng mặt và thất bại

Trong nhiều chương trình, một thao tác có thể **không tìm được** giá trị. Câu hỏi là: điều đó được biểu diễn thế nào để người gọi xử lý đúng?

### Null và None

```python
def find_score(name: str, scores: dict[str, int]) -> int | None:
    return scores.get(name)


value = find_score("Lan", {"Lan": 0})
if value is None:
    print("Không có điểm")
else:
    print("Điểm:", value)  # Điểm: 0
```

Dùng `value is None` giúp phân biệt **không có kết quả** với giá trị hợp lệ bằng 0. Không nên viết `if not value` trong trường hợp này, vì `0` cũng được xem là false trong Python.

Kiểu `int | None` mô tả rõ giá trị trả về có thể là số nguyên hoặc `None` theo hệ thống type hints Python hiện đại. Công cụ kiểm tra kiểu có thể yêu cầu người dùng xét nhánh `None` trước khi thực hiện phép toán số.

### Nullability phải được đưa vào hợp đồng

Trong một ngôn ngữ hỗ trợ non-nullable reference, một biến dự kiến không được null có thể được bảo vệ bằng kiểm tra tĩnh ở những khu vực phù hợp. Nhưng mức bảo đảm khác nhau tùy chế độ:

- **TypeScript** có tùy chọn `strictNullChecks`; khi bật, `null`/`undefined` thường phải được xét rõ theo kiểu.
- **Kotlin** phân biệt những kiểu nullable như `String?` với `String` trong hệ thống kiểu.
- **Java** có thể dùng `null` với nhiều kiểu tham chiếu; annotation và công cụ phân tích bổ sung có thể giúp nhưng cơ chế mặc định không loại bỏ toàn bộ `NullPointerException`.
- **Python** mô tả nullable qua `T | None` cho type checker nhưng runtime không tự kiểm tra annotation.

Không nên kết luận “ngôn ngữ có hệ thống kiểu tĩnh thì không có null”.

### Result giúp diễn đạt lỗi dự kiến

Một API có thể chọn:

```text
parse_number(text) -> Result[Int, ParseError]
```

với hai trường hợp:

```text
Ok(value)
Err(error)
```

Đó là một cách mô hình hóa **thành công/thất bại dự kiến** thành các biến thể có kiểu. Ngôn ngữ như Rust dùng `Result<T,E>` rộng rãi; ngôn ngữ khác có thể dùng union, enum, class hierarchy, ngoại lệ hoặc tuple. Quan trọng là phân biệt **lỗi dữ liệu thông thường** với **lỗi hệ thống không lường trước**.

### Xử lý tất cả các biến thể

Trong các ngôn ngữ có kiểm tra đầy đủ nhánh `match` hoặc `switch`, compiler có thể giúp phát hiện **trường hợp chưa được xử lý** khi sum type có thêm biến thể.

Ví dụ Rust:

```rust
fn describe(result: Result<i32, String>) -> String {
    match result {
        Ok(value) => format!("Giá trị: {}", value),
        Err(message) => format!("Lỗi: {}", message),
    }
}
```

Hai nhánh bao phủ hai biến thể chuẩn của `Result`. Nếu ứng dụng tạo enum riêng có thêm biến thể mới, các điểm xử lý `match` đầy đủ có thể được compiler nhắc phải cập nhật.

**Giới hạn:** Một kiểu `Result` bảo đảm người gọi nhìn thấy các dạng giá trị đã khai báo, không tự bảo đảm **nội dung chuỗi lỗi** hay **giá trị thành công** đúng theo nghiệp vụ.

## 15. Tính thay đổi được, aliasing và quản lý vòng đời

Kiểu không chỉ có thể mô tả **dạng giá trị** mà còn có thể giới hạn **cách tham chiếu, thay đổi hoặc sở hữu dữ liệu**.

### Aliasing: nhiều tên cùng tham chiếu

```python
items = [1, 2]
alias = items
alias.append(3)

print(items)  # [1, 2, 3]
```

`items` và `alias` tham chiếu cùng một danh sách. Nếu một hàm nhận `items` và thay đổi nó, chương trình gọi có thể quan sát tác dụng phụ. Điều này liên quan đến **hợp đồng hàm và tính đúng của các cấu trúc dữ liệu chia sẻ**.

Đừng nhầm với:

```python
items = [1, 2]
copy = items.copy()
copy.append(3)

print(items)  # [1, 2]
```

Ở đây `copy` là một danh sách khác. Nhưng đó là **sao chép nông**: nếu phần tử là một object mutable bên trong, các tham chiếu lồng nhau vẫn có thể được chia sẻ.

### Một kiểu “chỉ đọc” và đối tượng bất biến

Một giao diện đọc như `Sequence[T]` của Python không công bố `append`, nên phần mã phụ thuộc vào `Sequence` không nên sửa qua phương thức ấy. Tuy nhiên, đối tượng thật có thể vẫn là `list` và được nơi khác sửa, và các phần tử bên trong có thể mutable.

Do đó cần phân biệt:

- **Không có quyền sửa qua giao diện đang dùng**.
- **Đối tượng thật sự bất biến**.
- **Không có nơi nào khác đang giữ tham chiếu và sửa dữ liệu**.

Ba tính chất này không tự tương đương.

### Rust: kiểu và quyền mượn

Rust đưa một phần quy tắc **quyền sở hữu (ownership), mượn (borrowing) và vòng đời (lifetime)** vào hệ thống kiểu và kiểm tra biên dịch. Ví dụ:

```rust
fn sum_values(values: &[i32]) -> i32 {
    values.iter().sum()
}

fn main() {
    let numbers = vec![1, 2, 3];
    let total = sum_values(&numbers);
    println!("{}", total);  // 6
}
```

Tham số `&[i32]` là một **shared slice reference** để đọc một dãy số nguyên, không cấp quyền sửa dữ liệu qua tham chiếu ấy trong mã an toàn thông thường.

Rust còn có `&mut T` cho mượn mutable với ràng buộc độc quyền ở phạm vi được compiler kiểm tra, cùng các mô hình cho chia sẻ có đồng bộ khi cần. Điều này có thể giúp ngăn **nhiều lỗi về quyền sở hữu và data race trong safe Rust**.

Nhưng không nên nói hệ thống kiểu Rust chứng minh chương trình **không bao giờ lỗi logic, không bao giờ deadlock hoặc không bao giờ tràn số**. Các bảo đảm về bộ nhớ và quyền sở hữu chỉ xử lý một tập vấn đề nhất định; unsafe code, FFI và các điều kiện runtime vẫn cần được phân tích.

### Kiểu và tài nguyên ngoài RAM

Một số hệ thống kiểu/API còn có thể thể hiện trạng thái vòng đời như “file đã mở”, “transaction chưa commit”, hoặc “socket đã đóng”. Những hướng như **typestate** giúp hạn chế gọi thao tác sai thứ tự, ví dụ không cho gửi dữ liệu khi kết nối chưa mở.

Trong nhiều ngôn ngữ phổ thông, các quy tắc này vẫn được giữ bằng **kiểm tra runtime, tài liệu và test**. Ý nghĩa của một hệ thống kiểu mạnh hơn không phải “nhiều annotation”, mà là **đưa được ràng buộc quan trọng vào những quy tắc mà công cụ có thể kiểm tra**.

## 16. Dữ liệu đi qua API, tệp, JSON và SQL: kiểm tra kiểu tại ranh giới

Một kiểu được khai báo trong mã nguồn không chứng minh rằng dữ liệu bên ngoài có dạng đúng.

### JSON không mang mọi kiểu nghiệp vụ

Xét dữ liệu nhận từ HTTP:

```json
{
  "user_id": "00123",
  "quantity": 2,
  "unit_price_minor": 1500
}
```

`user_id` được lưu thành chuỗi để **giữ nguyên các số 0 đầu**, dù nó trông giống số. `quantity` và `unit_price_minor` lại có ý nghĩa số học.

Một hàm nhận object này cần kiểm tra:

- Trường bắt buộc có tồn tại không?
- Kiểu thực tế là chuỗi, số, Boolean, null hay một cấu trúc khác?
- Có nằm trong miền hợp lệ như `quantity > 0` không?
- Có dùng đúng đơn vị và mã hóa không?
- Có bị truyền số vượt phạm vi biểu diễn an toàn của ngôn ngữ nhận không?

### Ví dụ Python kiểm tra dữ liệu ở biên

```python
from typing import TypedDict


class OrderLine(TypedDict):
    user_id: str
    quantity: int
    unit_price_minor: int


def parse_order_line(data: object) -> OrderLine:
    if not isinstance(data, dict):
        raise TypeError("Cần object JSON")

    user_id = data.get("user_id")
    quantity = data.get("quantity")
    unit_price = data.get("unit_price_minor")

    if not isinstance(user_id, str) or not user_id:
        raise ValueError("user_id phải là chuỗi không rỗng")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity phải là số nguyên dương")
    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("unit_price_minor phải là số nguyên không âm")

    return {
        "user_id": user_id,
        "quantity": quantity,
        "unit_price_minor": unit_price,
    }
```

`TypedDict` giúp **mô tả kiểu tĩnh của một dict có khóa đã biết**, nhưng không tự xác thực JSON. Hàm `parse_order_line` thực hiện kiểm tra runtime và chỉ tạo kết quả hợp lệ theo những điều kiện được nêu.

**Một giới hạn cố ý:** ví dụ chưa kiểm tra mọi quy tắc về `user_id`, độ rộng số nguyên khi truyền qua hệ thống khác hoặc số lượng tối đa. Đó là các điều kiện **thuộc hợp đồng của ứng dụng** cần bổ sung nếu có.

### Trong TypeScript, `as T` không phải validator

```typescript
type Order = { quantity: number };

const payload: unknown = JSON.parse('{"quantity": "many"}');
const unsafeOrder = payload as Order;

// Assertion không đổi "many" thành number.
console.log(typeof unsafeOrder.quantity); // "string"
```

Type assertion có thể giúp mô tả sự chắc chắn của người viết cho compiler, nhưng **không kiểm tra giá trị runtime**. Cần type guard, schema validator hoặc parsing đúng nghĩa khi dữ liệu chưa được tin cậy.

### SQL cũng có hệ kiểu và giới hạn

Một cột có khai báo `INTEGER` hoặc `DECIMAL(12,2)` có ý nghĩa về miền dữ liệu và phép toán ở cơ sở dữ liệu, nhưng quy tắc ép kiểu, độ rộng, precision/scale và xử lý tràn **khác nhau theo hệ quản trị**.

Khi ứng dụng đọc giá trị:

- Số nguyên lớn có thể vượt miền an toàn của `Number` trong JavaScript.
- Giá thập phân có thể mất độ chính xác nếu tự đổi sang binary floating-point.
- Giá trị `NULL` ở SQL cần được ánh xạ vào mô hình nullable/Option phù hợp.
- Chuỗi thời gian cần quy ước đơn vị, múi giờ và cách diễn giải.

Kiểu ở nhiều tầng cần **hợp đồng chuyển đổi rõ ràng**, không phải cứ cùng tên `int` hoặc `number` là chắc chắn tương đương.

## 17. Kiểu dữ liệu ảnh hưởng đến thuật toán và cấu trúc dữ liệu

Hệ thống kiểu không chỉ giúp công cụ báo lỗi. Kiểu của phần tử còn quyết định **phép toán nào có thể sử dụng, chi phí một thao tác và dữ liệu chiếm bao nhiêu bộ nhớ**.

### Sắp xếp cần quy tắc so sánh

Một thuật toán sắp xếp có thể chỉ cần giao diện:

```text
compare(a, b) -> negative / zero / positive
```

hoặc một hàm tạo khóa:

```python
records = [
    {"name": "Lan", "score": 8},
    {"name": "Minh", "score": 9},
]

sorted_records = sorted(records, key=lambda row: row["score"])
```

Hệ thống kiểu có thể yêu cầu hàm `key` trả giá trị so sánh được, nhưng vẫn phải giải quyết **thứ tự có ý nghĩa**. Nếu `score` có thể là `None` hoặc chuỗi, cần quy tắc rõ; nếu một bộ so sánh tự viết không nhất quán, thuật toán có thể cho kết quả sai hoặc phụ thuộc cài đặt.

### Bảng băm cần quan hệ bằng nhau và mã băm

Một `Map[K,V]` được cài đặt bằng hash table cần hàm băm và quan hệ bằng nhau phù hợp. Một quy tắc quan trọng:

\[
a=b\implies hash(a)=hash(b).
\]

Chiều ngược lại **không bắt buộc** vì va chạm băm là hiện tượng bình thường. Nếu khóa mutable thay đổi nội dung liên quan tới mã băm sau khi đưa vào Map, tra cứu có thể không còn đúng.

Ở Python, `dict` yêu cầu khóa hashable. Không thể dùng `list` thông thường làm khóa:

```python
cache = {}

cache[(1, 2)] = "ok"       # Tuple gồm int có thể dùng làm khóa.
# cache[[1, 2]] = "bad"   # TypeError: list không hashable.
```

Việc kiểm tra hashability là một phần của **hợp đồng cấu trúc dữ liệu**, không phải chỉ là giới hạn cú pháp.

### Số học và miền kiểu

Một thuật toán cộng `n` giá trị có thể có `O(n)` phép cộng. Nhưng:

- Nếu phần tử là số nguyên 32 bit, kết quả trung gian có thể tràn.
- Nếu phần tử là số nguyên tùy ý, chi phí phép cộng tăng theo số bit của số lớn.
- Nếu phần tử là binary floating-point, thứ tự cộng có thể ảnh hưởng sai số.
- Nếu phần tử là số thập phân với quy tắc làm tròn, cần xác định precision và thời điểm làm tròn.

Do đó, “`O(n)` phép cộng” là một **mô hình phép toán**; thời gian và tính đúng cụ thể phụ thuộc vào kiểu số và biểu diễn.

### Kiểu phần tử và bố trí bộ nhớ

Mảng gồm một triệu số nguyên 64 bit được lưu trực tiếp trong vùng liên tiếp có khoảng 8 MB payload. Nhưng một triệu object số nguyên được tham chiếu qua danh sách có thể cần thêm **mảng tham chiếu, header và bộ cấp phát**.

Cùng một cấu trúc trừu tượng “dãy số nguyên” có thể tạo ra mẫu cache và bộ nhớ khác nhau tùy **runtime và kiểu container**. Các lựa chọn như mảng đồng nhất kiểu, AoS/SoA, danh sách liên kết và bảng băm cần được đánh giá cả về **độ đúng thao tác** lẫn **hiệu năng trong môi trường thật**.

## 18. Thiết kế kiểu để tránh nhầm lẫn nghiệp vụ

Một hệ thống kiểu có giá trị khi nó giúp biểu đạt **những khác biệt thật sự quan trọng** của bài toán.

### Hai đại lượng cùng là số nguyên nhưng khác nghĩa

`user_id` và `amount_minor` có thể đều là số nguyên, nhưng không nên được xem là cùng một loại dữ liệu về mặt nghiệp vụ. Ví dụ:

```python
def charge(user_id: int, amount_minor: int) -> None:
    ...


# Cùng kiểu int nên trình kiểm tra kiểu đơn giản
# không tự biết hai tham số đã bị đảo chỗ:
charge(5000, 42)
```

Nếu người viết dự định `user_id=42` và `amount_minor=5000`, cách gọi trên **sai nghĩa nhưng đúng chữ ký kiểu nguyên**.

### Nominal newtype trong Python

```python
from typing import NewType

UserId = NewType("UserId", int)
MoneyMinor = NewType("MoneyMinor", int)


def charge(user_id: UserId, amount: MoneyMinor) -> None:
    print(f"Thu {amount} đơn vị nhỏ từ người dùng {user_id}")


charge(UserId(42), MoneyMinor(5000))
```

Một công cụ kiểm tra kiểu tĩnh có thể phân biệt `UserId` và `MoneyMinor` khi sử dụng đúng annotation. Tuy nhiên, **`NewType` trong Python là tiện ích type checking**, không tạo một lớp wrapper runtime độc lập: `UserId(42)` trả về giá trị `int` tương ứng. Nó không tự xác thực miền ID hợp lệ hoặc số tiền không âm.

Để kiểm tra runtime, có thể tạo factory/constructor với validation:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Money:
    minor_units: int

    def __post_init__(self) -> None:
        if type(self.minor_units) is not int or self.minor_units < 0:
            raise ValueError("Số tiền phải là số nguyên không âm")


price = Money(1500)
```

Đây là một **kiểu miền (domain type)** với điều kiện hợp lệ được kiểm tra ở constructor thông thường. Nếu dùng `object.__new__`, công cụ phản chiếu hoặc can thiệp vào internals, ràng buộc của class Python không phải hàng rào an ninh tuyệt đối; trong phạm vi mã ứng dụng thường, đây vẫn là cách tập trung validation hữu ích.

### Các đơn vị đo là một bài toán kiểu

Một hàm nhận:

```python
def estimate_time(distance: float, speed: float) -> float:
    return distance / speed
```

có thể bị gọi với `distance` tính bằng **mét** và `speed` tính bằng **kilômét/giờ**, khiến kết quả sai đơn vị dù mọi giá trị là `float` hợp lệ.

Hợp đồng tốt hơn có thể công bố:

```python
def estimate_seconds(distance_meters: float, speed_meters_per_second: float) -> float:
    if speed_meters_per_second <= 0:
        raise ValueError("Tốc độ phải dương")
    return distance_meters / speed_meters_per_second
```

Muốn kiểm tra mạnh hơn ở thời điểm biên dịch, ngôn ngữ/thư viện có thể mô hình hóa `Meters`, `Seconds` và `MetersPerSecond` thành các kiểu riêng hoặc sử dụng hệ thống đơn vị. Chỉ đặt tên rõ giúp người đọc, nhưng **chưa đủ loại bỏ nhầm đơn vị bằng kiểm tra kiểu** nếu vẫn dùng cùng `float`.

### Thiết kế trạng thái không mâu thuẫn

Một mô hình đơn hàng với `paid: bool`, `cancelled: bool`, `delivered: bool` có thể tạo tổ hợp khó hiểu như vừa giao vừa hủy theo những quy tắc nghiệp vụ cụ thể.

Một `enum` và một kiểu trạng thái có các trường hợp rõ ràng có thể giúp thu hẹp các lựa chọn. Tuy nhiên, nếu đơn hàng có thể có nhiều chiều trạng thái độc lập — thanh toán, vận chuyển, hoàn tiền — ép tất cả vào một enum phẳng có thể tạo **quá nhiều biến thể**. Cần phân tích thực thể và bất biến nghiệp vụ trước khi chọn kiểu.

### Quy trình lựa chọn kiểu cho một trường dữ liệu

1. **Ý nghĩa của giá trị là gì?** Định danh, số lượng, tiền, thời điểm, trạng thái, văn bản?
2. **Miền giá trị hợp lệ là gì?** Có thể rỗng, âm, rất lớn, không hữu hạn hoặc thiếu không?
3. **Các thao tác nào có nghĩa?** Cộng/trừ, so sánh, tra cứu, duyệt, đổi đơn vị?
4. **Có thể nhầm với loại dữ liệu khác cùng biểu diễn không?** Nếu có, cân nhắc kiểu miền riêng.
5. **Giới hạn runtime và truyền dữ liệu là gì?** Overflow, precision, JSON, SQL, encoding?
6. **Ai bảo vệ bất biến?** Type checker, constructor, parser, database constraint, test hay nhiều lớp cùng phối hợp?

Một lựa chọn kiểu tốt **ngăn được những sai lầm phổ biến trước khi chúng lan ra toàn hệ thống**, đồng thời giữ giao diện đủ đơn giản để người dùng hiểu.

## 19. Hệ thống kiểu, kiểm chứng và độ an toàn: các mức bảo đảm

Một khái niệm quan trọng trong lý thuyết ngôn ngữ là **type safety**: theo mô hình ngữ nghĩa và quy tắc kiểu đã định nghĩa, chương trình được kiểm tra kiểu thích hợp không đi vào những trạng thái lỗi kiểu bị loại trừ bởi hệ thống ấy.

Trong một số lý thuyết kiểu, người ta dùng hai thuộc tính nền tảng:

- **Progress:** biểu thức đóng, có kiểu hợp lệ, hoặc đã là giá trị, hoặc có thể thực hiện một bước tính tiếp theo — dưới những giả định của ngôn ngữ hình thức đang xét.
- **Preservation (subject reduction):** nếu biểu thức có kiểu `T` và thực hiện một bước, biểu thức mới vẫn có kiểu phù hợp theo quy tắc.

Ký hiệu ý tưởng:

\[
\Gamma\vdash e:T,\quad e\longrightarrow e'
\quad\Longrightarrow\quad
\Gamma\vdash e':T.
\]

Đây là một dạng mô tả của **preservation** trong một hệ kiểu đơn giản; hệ kiểu có **subtyping**, hiệu ứng, exception hoặc trạng thái bộ nhớ thường cần mệnh đề chính xác hơn. Các định lý loại này được chứng minh cho **ngôn ngữ hình thức cụ thể**, không tự động áp dụng nguyên vẹn cho mọi ngôn ngữ sản xuất.

### Type safety không đồng nghĩa mọi chương trình đều an toàn tuyệt đối

Một chương trình được kiểm tra kiểu có thể vẫn:

- Chạy vô hạn mà không hoàn thành.
- Tiêu tốn hết RAM hoặc gặp lỗi I/O.
- Trả kết quả sai bài toán.
- Tràn số theo quy tắc ngôn ngữ.
- Dùng thuật toán mật mã không an toàn.
- Bị lỗi logic phân quyền.
- Gặp lỗi ở chỗ dùng unsafe, FFI hoặc dữ liệu runtime ngoài kiểm soát.

Điều hệ thống kiểu loại trừ phụ thuộc vào **các loại trạng thái lỗi được mô hình hóa**.

### Kiểm tra kiểu tĩnh không luôn “sound” theo nghĩa tuyệt đối

Một trình kiểm tra kiểu có thể chọn đánh đổi giữa **độ an toàn, mức linh hoạt và khả năng tương thích**. Ví dụ, TypeScript có những tính năng như `any` và type assertions; dùng chúng có thể bỏ qua nhiều kiểm tra.

```typescript
let value: any = "hello";
const length: number = value; // Được chấp nhận do any.
console.log(typeof length);   // "string" ở runtime.
```

Tên biến `length` được khai báo `number` trong TypeScript, nhưng dữ liệu thật vẫn là chuỗi. Đây không chứng minh “kiểu tĩnh vô ích”; nó minh họa rằng **các escape hatch và vùng không được kiểm tra** làm suy yếu những bảo đảm có thể rút ra.

### Gradual typing

**Gradual typing** là hướng cho phép kết hợp những vùng được gán kiểu tĩnh với các vùng có kiểu động hoặc không được mô tả đầy đủ. Trong môi trường như Python với type hints, người viết có thể thêm annotation từng phần mà không cần chuyển toàn bộ dự án sang kiểu tĩnh ngay lập tức.

Đổi lại, điểm tiếp giáp giữa những vùng có thông tin kiểu khác nhau cần được quản lý: **một annotation tĩnh không thể tự bảo đảm rằng mọi dữ liệu phát sinh tại runtime đều hợp lệ**. Validation và các contract tests vẫn đặc biệt quan trọng tại API, plugin, I/O và dữ liệu bên ngoài.

## 20. Những ngộ nhận thường gặp

### “Kiểu tĩnh nghĩa là phải ghi kiểu cho từng biến”

Không. Nhiều ngôn ngữ hỗ trợ **suy luận kiểu** như Java `var` hoặc TypeScript, nên kiểu có thể được kiểm tra tĩnh dù cú pháp không ghi rõ mọi annotation.

### “Kiểu động nghĩa là không có kiểu”

Không. Giá trị runtime trong Python và JavaScript vẫn có kiểu hoặc tập tính chất theo ngữ nghĩa ngôn ngữ; nhiều phép toán kiểm tra và phản ứng với kiểu thực tế khi chạy.

### “Dùng TypeScript thì không cần kiểm tra JSON”

Không. TypeScript không tự xác thực dữ liệu mạng ở runtime; type assertion không biến một chuỗi thành số.

### “Ghi `quantity: int` nghĩa là quantity không âm”

Không. Kiểu số nguyên thông thường bao gồm nhiều giá trị ngoài miền số lượng hợp lệ; cần validation hoặc kiểu ràng buộc phù hợp.

### “Một cast là phép chuyển đổi luôn an toàn”

Không. Cast có thể mất các số 0 đầu, cắt phần thập phân, làm tròn số nguyên lớn hoặc vượt miền kiểu đích.

### “Hai loại dữ liệu cùng lưu bằng 64 bit thì tương thích về nghĩa”

Không. Mã người dùng, tiền và thời điểm có thể dùng cùng kích thước byte nhưng là các khái niệm khác nhau, cần quy tắc và đơn vị riêng.

### “Giao diện giống nhau thì hành vi chắc chắn giống nhau”

Không. Một lớp có phương thức `withdraw` giống kiểu tham số nhưng tự trừ phí không công bố vẫn có thể vi phạm hợp đồng hành vi.

### “Generic nghĩa là mọi kiểu đều hỗ trợ mọi phép toán”

Không. Hàm generic cần **ràng buộc thao tác** hoặc nhận thêm bộ so sánh/hàm chuyển đổi khi muốn sắp xếp, cộng hoặc băm các phần tử.

### “`List[Dog]` luôn thay được `List[Animal]`”

Không nhất thiết. Nếu danh sách mutable cho thêm `Cat` thì kỳ vọng chỉ chứa `Dog` bị phá vỡ; phải xét quy tắc variance và khả năng ghi.

### “`None` và số 0 đều biểu thị không có kết quả”

Không. `0` có thể là giá trị hợp lệ; dùng `is None` để phân biệt giá trị vắng mặt trong mô hình Python phù hợp.

### “`NewType` của Python tạo lớp wrapper có kiểm tra runtime”

Không. `NewType` phục vụ hệ thống gợi ý kiểu tĩnh; cần constructor/validator riêng nếu muốn kiểm tra dữ liệu ở runtime.

### “Có type safety nghĩa là không còn lỗi”

Không. Kiểu thường chỉ bảo đảm một lớp thuộc tính đã mô hình hóa; lỗi logic, overflow, deadlock, bảo mật và yêu cầu nghiệp vụ vẫn cần được kiểm tra.

### “Thêm nhiều annotation là đủ để hệ thống an toàn”

Không. Annotation phải **đúng ý nghĩa**, được công cụ kiểm tra sử dụng ở phạm vi phù hợp và đi cùng validation tại ranh giới. Chú thích sai kiểu hoặc lạm dụng `Any`/`any` có thể che giấu vấn đề.

### “Kiểu dữ liệu không ảnh hưởng hiệu năng”

Không. Kích thước, biểu diễn, cấp phát object, bố trí bộ nhớ và chi phí số học có thể khác nhau giữa kiểu nguyên cố định, số nguyên lớn, số thực, chuỗi và các container.

## 21. Bài tập tự luyện

Hãy làm trước khi xem đáp án. Với mỗi bài, phân biệt rõ **kiểu tĩnh**, **giá trị runtime**, **quy tắc thao tác** và **hợp đồng nghiệp vụ**; đừng chỉ dựa vào tên kiểu.

**Bài 1 — Giá trị và kiểu.** Trong Python, `42`, `"42"` và `True` khác nhau thế nào? `42 + 5` và `"42" + "5"` cho kết quả gì? Vì sao không nên coi Boolean là số lượng dù `bool` có quan hệ kế thừa với `int` trong Python?

**Bài 2 — Kiểu tĩnh và động.** Một hàm Python không annotation nhận `a`, `b` và trả `a + b`. Chạy với `(2,3)`, `("2","3")` và `("2",3)` lần lượt xảy ra gì? Một hàm Java `add(int,int)` khác ở bước nào?

**Bài 3 — Suy luận kiểu.** Java khai báo `var count = 10;` rồi gán `count = "ten";`. Vì sao không hợp lệ dù tác giả không viết `int` lúc khai báo?

**Bài 4 — Chuyển kiểu mất thông tin.** Khi đổi chuỗi `"00042"` sang số nguyên 42, thông tin nào biến mất? Hãy nêu một bài toán thực tế mà chuỗi phải được giữ nguyên.

**Bài 5 — Số nguyên và float.** Cho `x = 2**53 + 1` trong Python dùng binary64 thông dụng khi đổi sang `float`. Giải thích vì sao `int(float(x)) == x` có thể là `False`, mặc dù kiểu đích vẫn là một số.

**Bài 6 — Type hints và runtime.** Với `def f(x: int) -> int: return x + 1`, nếu gọi `f("3")` trong Python, annotation có tự ngăn lời gọi không? Dự kiến lỗi gì phát sinh?

**Bài 7 — Nominal và structural.** Hai lớp Java `Point` và `Size` có cùng hai trường `int x,y` nhưng không kế thừa nhau. Có thể gán một `Size` cho biến `Point` không? Một hàm TypeScript nhận `{x:number,y:number}` có thể chấp nhận một object có thêm `label:string` theo quan hệ cấu trúc trong trường hợp thông thường không?

**Bài 8 — Generic.** Viết chữ ký type-hinted Python cho hàm `last` nhận `list[T]` không rỗng và trả phần tử cuối cùng kiểu `T`. Vì sao `def last(items: list[object]) -> object` kém chính xác về quan hệ kiểu?

**Bài 9 — Variance.** Giả sử `Dog <: Animal`. Nếu một `list[Dog]` được truyền như `list[Animal]` và hàm nhận được phép thêm `Cat`, điều gì sai? Tại sao `Sequence[Animal]` có thể phù hợp hơn khi chỉ đọc?

**Bài 10 — Nullable.** Hàm tìm điểm trả `int | None`. Nếu một học sinh có điểm 0, điều kiện `if not result` có vấn đề gì? Nên kiểm tra thế nào?

**Bài 11 — Product và sum type.** Một kết quả tra người dùng có trạng thái `found`, `not_found`, `storage_error`. Vì sao một tagged union tốt hơn ba trường độc lập `success:bool`, `user:User|null` và `error:string|null` trong việc loại bỏ trạng thái mâu thuẫn?

**Bài 12 — Type assertion và validation.** Trong TypeScript, `JSON.parse` trả object có `quantity: "many"`. Người viết dùng `as {quantity:number}`. Runtime có tự chuyển `"many"` thành số không? Nêu cách bảo vệ đúng.

**Bài 13 — Miền nghiệp vụ.** `quantity: int` trong Python có bảo đảm số lượng dương không? Hãy viết điều kiện kiểm tra runtime để chấp nhận `quantity` là số nguyên dương và loại `True`.

**Bài 14 — Thiết kế kiểu tiền.** `user_id` và `amount_minor` đều là `int`. Làm cách nào giảm nguy cơ đảo thứ tự tham số khi gọi hàm? `NewType` có tự kiểm tra số tiền không âm ở runtime không?

**Bài 15 — Kiểu đơn vị đo.** Một hàm tính thời gian `distance / speed` dùng khoảng cách đo bằng mét nhưng vận tốc đo bằng km/giờ. Tại sao type checker chỉ thấy hai `float` thường không phát hiện lỗi? Đề xuất cách diễn đạt hợp đồng tốt hơn.

**Bài 16 — Kiểu và cấu trúc dữ liệu.** Vì sao `dict` trong Python không nhận `list` thông thường làm khóa? Nếu một kiểu khóa có `a == b` nhưng `hash(a) != hash(b)`, điều gì có thể sai?

**Bài 17 — Aliasing và bất biến.** Hai tên tham chiếu cùng một `list` Python; một tên gọi `append`. Tên còn lại quan sát gì? Một interface chỉ đọc có tự ngăn mọi nơi khác sửa dữ liệu không?

**Bài 18 — Giới hạn hệ thống kiểu.** Một chương trình Java dùng đúng kiểu `int` nhưng cộng hai giá trị rất lớn; một chương trình Rust an toàn về bộ nhớ nhưng rơi vào vòng lặp vô hạn. Đây có phải phản ví dụ chứng minh các hệ thống kiểu vô ích không? Giải thích lớp bảo đảm mà kiểu cung cấp và lớp bảo đảm còn thiếu.

**Bài 19 — Kiểm tra dữ liệu API.** API nhận JSON với `user_id="00123"`, `quantity=2` và `unit_price_minor=1500`. Trường nào nên giữ là chuỗi? Những kiểm tra nào phải làm trước khi đưa dữ liệu vào hàm tính tiền? Vì sao chỉ khai báo `TypedDict` không đủ?

**Bài 20 — Khả năng thay thế theo hành vi.** Hai lớp cùng cài `withdraw(amount: int) -> int`. Lớp A chỉ trừ `amount` khỏi số dư; lớp B lặng lẽ trừ thêm phí. Một hàm chỉ biết chữ ký có thể coi chúng tương đương không? Trường hợp nào B vẫn có thể được dùng hợp lệ?

### Đáp án và gợi ý

**Bài 1.** `42` là `int`, `"42"` là `str`, `True` là `bool`. `42 + 5 = 47`; `"42" + "5" = "425"`. Boolean mô tả sự thật/giả, còn số lượng có miền và thao tác khác; không nên dựa vào chi tiết `bool` là lớp con `int` của Python để trộn lẫn hai ý nghĩa.

**Bài 2.** `(2,3)` trả 5; hai chuỗi trả `"23"`; chuỗi và số nguyên gây `TypeError` khi phép cộng chạy. Với Java `add(int,int)`, việc truyền chuỗi như `"2"` vào tham số `int` thường bị từ chối khi biên dịch trước khi chạy.

**Bài 3.** `var` trong Java thực hiện **suy luận kiểu tĩnh** từ `10` là `int`. Gán chuỗi không tương thích, dù không có từ khóa `int` ở nguồn ban đầu.

**Bài 4.** Mất các số 0 ở đầu và độ dài biểu diễn. Mã bưu chính, mã tài khoản, mã hàng hoặc định danh `"00042"` nên được giữ là chuỗi nếu những ký tự ấy thuộc danh tính.

**Bài 5.** Binary64 có độ chính xác hữu hạn; tại vùng trên \(2^{53}\), không phải mọi số nguyên liên tiếp đều biểu diễn được. `float(x)` có thể làm tròn thành số lân cận, nên đổi lại về nguyên không khôi phục được `x`.

**Bài 6.** Annotation không mặc định chặn lời gọi runtime. Trong ví dụ, biểu thức `"3" + 1` gây `TypeError` ở thời điểm thực thi; một type checker có thể phát hiện lỗi sớm nếu được chạy và được cấu hình phù hợp.

**Bài 7.** Java không tự coi hai lớp nominal khác nhau là tương thích chỉ vì có trường giống nhau. Trong TypeScript, một object đã có kiểu với `x`, `y` và `label` thường dùng được ở nơi cần `x`, `y` theo quan hệ structural; cần lưu ý các quy tắc cho object literal mới.

**Bài 8.** 

```python
from typing import TypeVar
T = TypeVar("T")

def last(items: list[T]) -> T:
    if not items:
        raise ValueError("Danh sách rỗng")
    return items[-1]
```

Kiểu `list[T] -> T` giữ quan hệ giữa phần tử và giá trị trả về; `list[object] -> object` làm mất thông tin đó. Với type checker Python, `list` còn có quy tắc invariance cần xét khi truyền `list[str]` tới `list[object]`.

**Bài 9.** Hàm có thể thêm `Cat` vào danh sách dự kiến chỉ có `Dog`. Vì vậy một mutable `list[Dog]` không được tự coi là `list[Animal]` theo quy tắc an toàn. `Sequence` là giao diện đọc, có thể cho phép quan hệ covariance phù hợp mà không cung cấp `append`.

**Bài 10.** `0` được xem là false nên `if not result` nhầm điểm 0 thành “không có điểm”. Dùng `if result is None` để phân biệt vắng mặt với giá trị hợp lệ.

**Bài 11.** Tagged union mô tả đúng một trong các biến thể, mỗi biến thể có những trường hợp lệ riêng; không tạo được trạng thái “`success=true` nhưng `user=null` và `error` có nội dung” trong dữ liệu hợp lệ của kiểu đã chọn, nếu runtime tuân theo cấu trúc.

**Bài 12.** Không. `as` không chuyển chuỗi `"many"` thành số. Cần kiểm tra kiểu runtime bằng type guard/schema validator, xử lý dữ liệu sai và chỉ dùng giá trị sau khi validation thành công.

**Bài 13.** `int` không bảo đảm dương. Một điều kiện rõ:

```python
if type(quantity) is not int or quantity <= 0:
    raise ValueError("quantity phải là số nguyên dương")
```

Dùng `type(...) is int` ở đây còn loại `True` vì `bool` là lớp con của `int` trong Python.

**Bài 14.** Có thể tạo kiểu miền riêng như `UserId` và `MoneyMinor` bằng `NewType` hoặc wrapper class; đồng thời dùng tham số có tên. `NewType` không tự xác thực giá trị ở runtime; cần kiểm tra miền số tiền riêng.

**Bài 15.** Hai đối số cùng `float` nên hệ thống kiểu phổ thông không biết đơn vị. Có thể đặt tên `distance_meters`, `speed_meters_per_second`, quy định rõ đơn vị và chuyển đổi trước khi tính. Nếu cần kiểm tra tĩnh mạnh hơn, dùng kiểu riêng cho đơn vị và phép toán hợp lệ.

**Bài 16.** `list` mutable và không hashable trong Python. Với bảng băm, các khóa bằng nhau phải có mã băm tương thích; vi phạm quan hệ này có thể khiến tra cứu hoặc nhóm khóa tương đương không hoạt động đúng.

**Bài 17.** Tên còn lại nhìn thấy phần tử mới vì hai tên cùng tham chiếu `list`. Giao diện chỉ đọc ngăn một số thao tác qua giao diện ấy, nhưng không tự ngăn nơi khác sửa object thật. Muốn bất biến mạnh hơn, cần thiết kế ownership hoặc kiểu bất biến phù hợp.

**Bài 18.** Không. Kiểu giúp loại trừ những lớp thao tác sai nhất định; nó không tự ngăn tràn nguyên theo ngữ nghĩa Java hay chứng minh tính kết thúc ở Rust. Cần thêm phân tích số học, kiểm tra tràn, bất biến vòng lặp và những công cụ xác minh phù hợp.

**Bài 19.** `user_id="00123"` nên giữ chuỗi vì các số 0 đầu có thể mang ý nghĩa định danh. Kiểm tra trường bắt buộc, kiểu runtime, `quantity` nguyên dương, `unit_price_minor` nguyên không âm, giới hạn số tiền và đơn vị theo nghiệp vụ. `TypedDict` là mô tả phục vụ kiểm tra kiểu tĩnh, không thực hiện validation JSON tự động.

**Bài 20.** Chỉ chữ ký không đủ chứng minh tương đương hành vi. Nếu A cam kết không có phí ngoài `amount`, B phá hợp đồng ấy. B chỉ phù hợp khi API công bố rõ phí và người gọi cho phép, hoặc khi phí được thể hiện trong một hợp đồng mới mà tất cả bên sử dụng cùng chấp nhận.

## 22. Quy trình thực hành và checklist thiết kế kiểu

Khi thiết kế một chương trình, module hoặc API mới, có thể đi theo **luồng suy luận** sau:

```mermaid
flowchart TD
    A["Ý nghĩa của dữ liệu là gì?"] --> B["Miền giá trị và đơn vị hợp lệ"]
    B --> C["Chọn kiểu và cấu trúc phù hợp"]
    C --> D["Định nghĩa giao diện và hợp đồng"]
    D --> E["Kiểm tra kiểu tĩnh khi có thể"]
    E --> F["Xác thực dữ liệu tại biên runtime"]
    F --> G["Thực thi thuật toán / I/O"]
    G --> H["Kiểm thử hành vi, lỗi và hiệu năng"]
    H --> I{"Hợp đồng được giữ?"}
    I -- "Chưa" --> B
    I -- "Có" --> J["Tích hợp và theo dõi"]
```

### Checklist chi tiết

1. **Giá trị này mang ý nghĩa gì?** Số lượng, mã định danh, số tiền, trạng thái, thời điểm, văn bản hay kết quả tùy chọn?
2. **Kiểu có mô tả đúng miền giá trị không?** Có các giá trị không hợp lệ như số âm, NaN, rỗng hoặc khóa thiếu cần loại bỏ không?
3. **Đã phân biệt giá trị và biểu diễn chưa?** Số bit, object header, dấu phẩy động, chuỗi mã hóa và cách lưu trữ có ảnh hưởng không?
4. **Có thao tác nào không có nghĩa với kiểu ấy không?** Ví dụ cộng mã định danh, lấy căn trạng thái Boolean hoặc so sánh những loại dữ liệu không có thứ tự.
5. **Kiểm tra kiểu xảy ra ở đâu?** Type checker trước khi chạy, runtime, hay cả hai? Có vùng không được kiểm tra hoặc `Any`/`any` không?
6. **Đã hiểu chuyển kiểu chưa?** Ép kiểu có mất số 0 đầu, cắt phần lẻ, mất độ chính xác hoặc vượt phạm vi kiểu đích không?
7. **Có cần suy luận kiểu hay annotation?** Giao diện công khai có đủ thông tin cho người dùng và công cụ không?
8. **Quan hệ tương thích dựa trên tên hay cấu trúc?** Có nguy cơ nhầm hai loại dữ liệu có cùng trường nhưng khác nghĩa không?
9. **Có đang dựa vào subtyping hợp lệ không?** Cài đặt thay thế có giữ **hợp đồng hành vi**, không chỉ chữ ký?
10. **Generic có đủ ràng buộc không?** Muốn sắp xếp, băm hoặc cộng thì đã nêu điều kiện về thao tác trên `T` chưa?
11. **Container có thể thay đổi không?** Variance, aliasing và quyền ghi có thể khiến việc thay kiểu không an toàn không?
12. **Đã mô tả trường hợp không có kết quả chưa?** Dùng `None`/`null`, Option hay Result có phân biệt đầy đủ các trạng thái không?
13. **Có trạng thái mâu thuẫn có thể biểu diễn không?** Có nên dùng sum type, enum hoặc kiểu miền thay cho nhiều cờ rời rạc?
14. **Đã có ranh giới kiểm tra dữ liệu không đáng tin chưa?** JSON, SQL, file, socket, HTTP, plugin và CLI phải được xác thực khi nhận vào.
15. **Các đơn vị và giới hạn số học có đúng không?** `int32`, `int64`, binary64, Decimal, BigInt có phù hợp miền và sai số chấp nhận?
16. **Có dùng kiểu miền để ngăn nhầm nghĩa không?** Ví dụ `UserId`, `MoneyMinor` và `DistanceMeters` không nên tráo nhau chỉ vì đều là số.
17. **Tài nguyên và vòng đời có được quản lý không?** Tham chiếu mutable, file descriptor, socket, transaction và vùng nhớ phải tuân hợp đồng riêng.
18. **Độ phức tạp có xét kiểu phần tử không?** Chi phí phép toán, bộ nhớ, cấp phát, cache và I/O có thể khác giữa các biểu diễn.
19. **Đã kiểm thử cả đường thành công và thất bại chưa?** Bao gồm đầu vào rỗng, giá trị biên, null, chuyển kiểu, số lớn và dữ liệu sai schema.
20. **Hệ thống kiểu bảo đảm được điều gì và không bảo đảm điều gì?** Không thay thế kiểm thử nghiệp vụ, xử lý lỗi vận hành, phân quyền hay chứng minh tính kết thúc.

### Bảng đối chiếu các công cụ bảo vệ tính đúng

| Công cụ/cơ chế | Điểm mạnh | Không tự bảo đảm |
| --- | --- | --- |
| Khai báo và suy luận kiểu tĩnh | Phát hiện nhiều trường hợp dùng sai kiểu trước khi chạy | Dữ liệu thật luôn hợp lệ, công thức nghiệp vụ đúng |
| Kiểm tra kiểu runtime | Phát hiện thao tác không hợp lệ khi giá trị thực xuất hiện | Mọi nhánh lỗi đều được thực thi trong kiểm thử |
| Generic, Protocol, interface | Giữ quan hệ giữa kiểu và thao tác có thể gọi | Mọi cài đặt giữ đúng ngữ nghĩa của thao tác |
| Nullable / Option / Result | Làm trường hợp thiếu giá trị hoặc lỗi dễ nhận biết | Người gọi thực sự xử lý đúng tất cả nhánh |
| Kiểu miền và constructor có validation | Tập trung quy tắc giá trị hợp lệ ở một nơi | Mọi dữ liệu ngoài đều đi qua constructor đúng cách |
| Ownership/borrowing | Có thể loại trừ nhiều lỗi về aliasing/vòng đời trong miền ngôn ngữ hỗ trợ | Lỗi logic, deadlock, số học, I/O và ứng dụng |
| Parser/schema validator | Kiểm tra hình dạng và một số quy tắc của dữ liệu bên ngoài | Nguồn dữ liệu có quyền truy cập hợp lệ hay đúng nghiệp vụ |
| Kiểm thử và chứng minh | Kiểm tra các trường hợp cụ thể hoặc thuộc tính đã hình thức hóa | Những yêu cầu không được đặc tả hoặc dữ liệu không được bao phủ |

### Tổng kết

**Kiểu dữ liệu** cho biết một giá trị là gì, có miền nào và được thao tác ra sao. **Hệ thống kiểu** dùng quy tắc để kiểm tra hoặc hướng dẫn cách kết hợp các giá trị, có thể phát hiện lỗi sớm, hỗ trợ diễn đạt giao diện và tạo nền tảng cho việc suy luận về chương trình.

Nhưng không có kiểu `int` chung chung nào tự biết một giá trị là **số tiền, mã người dùng hay số lượng không âm**; cũng không có annotation nào tự đảm bảo JSON từ mạng là đúng. Khi người lập trình biết kết hợp **kiểu dữ liệu, quy tắc kiểu, hợp đồng nghiệp vụ, validation tại biên và kiểm thử**, chương trình trở nên dễ hiểu hơn, khó nhầm lẫn hơn và đáng tin cậy hơn. Đó là vai trò sâu xa của hệ thống kiểu trong khoa học máy tính: **thu hẹp những trạng thái sai có thể diễn tả hoặc thực thi, để phần còn lại của bài toán trở nên rõ ràng và có thể kiểm chứng**.
