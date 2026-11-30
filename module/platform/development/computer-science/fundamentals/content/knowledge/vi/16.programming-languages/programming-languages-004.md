# Kiểm tra kiểu tĩnh, kiểm tra kiểu động và thời điểm phát hiện lỗi

> **Chương:** Ngôn ngữ lập trình  
> **Trọng tâm:** Hiểu kiểu dữ liệu được kiểm tra khi nào và bằng chứng nào giúp một chương trình được coi là hợp lệ; phân biệt kiểm tra trước khi chạy với kiểm tra tại thời điểm chạy; đồng thời nhận ra giới hạn của cả hai khi dữ liệu đi qua API, cơ sở dữ liệu, mạng và các thành phần bên ngoài.

Hãy hình dung một hệ thống thư viện nhận yêu cầu mượn sách:

```json
{
  "book_id": "BK-127",
  "quantity": "3"
}
```

Trường `quantity` đang là **chuỗi** `"3"`, trong khi chương trình cần một **số nguyên** để kiểm tra số bản mượn. Lỗi này có thể được phát hiện:

- **Trước khi chương trình chạy**, nếu mã nguồn dùng giá trị chuỗi ở vị trí yêu cầu số nguyên và công cụ kiểm tra kiểu phân tích được đường đi đó.
- **Khi thực thi một phép toán**, nếu kiểu giá trị thực tế không hỗ trợ thao tác, chẳng hạn cộng trực tiếp chuỗi với số nguyên trong Python.
- **Tại ranh giới nhận dữ liệu**, khi hệ thống chủ động xác thực JSON theo hợp đồng và từ chối `quantity` không phải số nguyên.
- **Muộn hơn nữa**, nếu chương trình âm thầm chuyển đổi hoặc bỏ qua sai khác kiểu, rồi tạo ra kết quả nghiệp vụ không đúng.

Không có một cơ chế kiểm tra kiểu duy nhất tự giải quyết mọi tình huống. Điều quan trọng là hiểu **mỗi cơ chế biết được điều gì, vào lúc nào, theo giả định nào**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích kiểu dữ liệu, phép toán hợp lệ, lỗi kiểu (*type error*) và hợp đồng dữ liệu.
2. Phân biệt **kiểm tra kiểu tĩnh** (*static type checking*) với **kiểm tra kiểu động** (*dynamic type checking*).
3. Phân biệt trục **tĩnh/động** với **biên dịch/thông dịch**, **kiểu mạnh/yếu** và **kiểu tường minh/suy luận kiểu**.
4. Xác định lỗi cú pháp, lỗi kiểu, lỗi khi thực thi, lỗi dữ liệu và lỗi logic có thể được phát hiện ở những giai đoạn nào.
5. Đọc ví dụ về kiểu tĩnh trong Java/TypeScript, kiểu động trong Python và kiểm tra kiểu tùy chọn trong Python.
6. Giải thích cơ chế kiểm tra khi chạy vẫn tồn tại trong nhiều ngôn ngữ có hệ thống kiểu tĩnh.
7. Sử dụng **union type**, **type narrowing**, **generic**, **type inference** và **gradual typing** ở mức nền tảng.
8. Hiểu vì sao kiểu tĩnh không chứng minh toàn bộ chương trình đúng, và kiểu động không đồng nghĩa mọi lỗi đều bị phát hiện muộn.
9. Thiết kế kiểm tra đầu vào tại **ranh giới tin cậy** với dữ liệu JSON, HTTP, SQL và thông điệp qua mạng.
10. Lựa chọn sự kết hợp kiểm tra kiểu, kiểm thử và ràng buộc dữ liệu phù hợp với bài toán thực tế.

## 2. Kiểu dữ liệu diễn tả điều gì?

Một **kiểu dữ liệu** (*type*) cung cấp một tập quy tắc về giá trị và các phép toán có thể áp dụng cho giá trị đó. Trong những mô hình kiểu khác nhau, nó cũng có thể thể hiện cấu trúc, khả năng, hành vi, quyền sở hữu hoặc những ràng buộc tinh vi hơn.

Ví dụ:

| Kiểu | Giá trị minh họa | Thao tác hợp lệ thường gặp |
| --- | --- | --- |
| Số nguyên | `3`, `-1` | Cộng, trừ, so sánh, đếm. |
| Chuỗi | `"BK-127"` | Ghép chuỗi, tìm đoạn con, lấy độ dài. |
| Boolean | `True`, `False` | Kiểm tra điều kiện, phủ định logic. |
| Danh sách số nguyên | `[1, 2, 3]` | Duyệt, lấy phần tử, tính tổng khi kiểu và giá trị phù hợp. |
| Đối tượng Book | `Book(id, title)` | Đọc thuộc tính hoặc gọi những phương thức đã định nghĩa. |

Trong Python:

```python
so_ban = 3
ma_sach = "BK-127"

assert so_ban + 2 == 5
assert ma_sach + "-A" == "BK-127-A"
```

Nhưng:

```python
# Trong Python, biểu thức này gây TypeError khi được thực thi:
# 3 + "2"
```

Toán tử `+` có thể dùng cho cả cộng số và ghép chuỗi, nhưng điều đó **không có nghĩa** mọi cặp kiểu đều được cộng với nhau.

### 2.1. Kiểu khác với giá trị hợp lệ về nghiệp vụ

Giả sử chương trình khai báo `quantity` là số nguyên. Những giá trị `-3`, `0`, `2` đều thuộc kiểu số nguyên, nhưng chính sách mượn sách có thể quy định:

\[
1\le\text{quantity}\le5.
\]

Hệ thống kiểu thông thường có thể xác nhận “đây là số nguyên”, nhưng **chưa chắc** xác nhận “nằm trong khoảng 1 đến 5”. Quy tắc miền giá trị cần kiểm tra riêng, trừ khi dùng một cơ chế kiểu/ràng buộc đủ biểu đạt và có công cụ kiểm chứng thích hợp.

### 2.2. Kiểu là một phần của hợp đồng giữa các thành phần

Khi một hàm nhận `quantity: int` và trả `total: int`, nó mô tả mong đợi giữa **người gọi** và **hàm**.

Khi một API nhận JSON qua mạng, hợp đồng còn có thể yêu cầu:

- Trường `quantity` phải xuất hiện.
- Giá trị phải là số nguyên, không phải chuỗi hoặc số thực.
- Giá trị phải trong một khoảng cụ thể.
- `book_id` phải có định dạng hợp lệ và trỏ tới đầu sách tồn tại.
- Người gọi phải có quyền thực hiện thao tác.

**Kiểm tra kiểu** giúp bảo vệ một phần hợp đồng; **xác thực dữ liệu và quy tắc nghiệp vụ** bảo vệ những phần còn lại.

## 3. Kiểm tra kiểu tĩnh và kiểm tra kiểu động

### 3.1. Kiểm tra kiểu tĩnh

**Kiểm tra kiểu tĩnh** xem xét cấu trúc chương trình **trước khi thực thi những đường đi đang được kiểm tra**, dùng kiểu khai báo, kiểu suy luận và các quy tắc của hệ thống kiểu.

Ví dụ TypeScript:

```typescript
function double(quantity: number): number {
  return quantity * 2;
}

const ok = double(3);

// Công cụ kiểm tra kiểu TypeScript báo lỗi:
// const wrong = double("3");
```

Khi phân tích lời gọi `double("3")`, bộ kiểm tra kiểu biết tham số cần `number` nhưng đối số là `string`. Nó có thể thông báo **trước khi lời gọi được chạy**.

Điều này đặc biệt có ích khi lỗi nằm trong một nhánh chưa được kiểm thử hoặc khi người lập trình đổi chữ ký một hàm được gọi từ nhiều nơi.

### 3.2. Kiểm tra kiểu động

**Kiểm tra kiểu động** sử dụng thông tin về giá trị/đối tượng trong **quá trình thực thi**. Tại một phép toán hoặc lời gọi, runtime có thể kiểm tra kiểu thực tế rồi chấp nhận hay từ chối thao tác.

Ví dụ Python:

```python
def double(quantity):
    return quantity * 2


assert double(3) == 6
assert double("3") == "33"
```

Trong Python, `"3" * 2` **không phát sinh lỗi kiểu**: đó là phép lặp chuỗi và cho kết quả `"33"`. Nếu nghiệp vụ mong một số bản sách bằng 6 thì đây là **lỗi logic/ngữ nghĩa**, dù chương trình vẫn thực thi hợp lệ theo quy tắc kiểu Python.

Nếu cố thực hiện:

```python
def add_one(quantity):
    return quantity + 1


assert add_one(3) == 4

# Khi gọi add_one("3"), Python sẽ phát sinh TypeError
# ở phép cộng giữa str và int.
```

Điểm khác biệt: với kiểu động, phép toán được kiểm tra theo **kiểu giá trị thực tế khi nó được chạy**. Nếu không bao giờ đi qua phép toán gây lỗi, có thể không quan sát thấy lỗi ấy trong lần chạy hiện tại.

### 3.3. Bảng so sánh ở mức nền tảng

| Khía cạnh | Kiểm tra kiểu tĩnh | Kiểm tra kiểu động |
| --- | --- | --- |
| Thời điểm điển hình | Trước khi thực thi mã được kiểm tra: lúc biên dịch, phân tích hoặc chạy công cụ riêng. | Khi mã chạy và thực hiện thao tác có yêu cầu kiểu. |
| Căn cứ | Kiểu khai báo/suy luận, cấu trúc cú pháp và quan hệ kiểu. | Kiểu và hành vi của đối tượng/giá trị thực tế. |
| Ưu điểm nổi bật | Có thể tìm nhiều lỗi ở đường đi chưa thực thi; hỗ trợ tái cấu trúc và công cụ phát triển. | Xử lý linh hoạt những giá trị được quyết định tại thời điểm chạy; runtime kiểm soát thao tác thực tế. |
| Giới hạn | Bị ràng buộc bởi thông tin và tính biểu đạt của hệ thống kiểu; không chứng minh mọi yêu cầu nghiệp vụ. | Lỗi có thể chỉ bộc lộ khi đường đi và giá trị cụ thể xuất hiện. |
| Cần kiểm thử không? | **Có.** | **Có.** |
| Cần kiểm tra đầu vào ngoài hệ thống không? | **Có.** | **Có.** |

“Kiểu tĩnh” và “kiểu động” mô tả **cơ chế kiểm tra**, không phải thước đo xếp hạng toàn diện ngôn ngữ nào tốt hơn.

## 4. Đừng nhầm tĩnh/động với biên dịch/thông dịch

Một ngộ nhận phổ biến:

> “Ngôn ngữ biên dịch thì kiểu tĩnh; ngôn ngữ thông dịch thì kiểu động.”

Mệnh đề này **không đúng**.

**Biên dịch** là quá trình chuyển đổi chương trình sang một biểu diễn khác, chẳng hạn mã máy hoặc bytecode. **Thông dịch** là một cách thực thi biểu diễn chương trình. Hệ thống hiện đại có thể kết hợp nhiều giai đoạn: biên dịch trước, bytecode, trình thông dịch, JIT và tối ưu lúc chạy.

**Kiểm tra kiểu** là một bài toán khác: xác định những phép toán hoặc cách kết hợp giá trị nào được phép theo một tập quy tắc.

### 4.1. Những ví dụ đối chiếu

| Công nghệ/ngôn ngữ | Kiểm tra kiểu thường dùng | Quá trình thực thi thường gặp |
| --- | --- | --- |
| **Java** | Chủ yếu kiểu tĩnh, với kiểm tra khi chạy cho những thao tác nhất định. | Biên dịch sang bytecode, JVM có thể thông dịch và/hoặc JIT. |
| **TypeScript** | Kiểm tra kiểu tĩnh trên mã TypeScript. | Thường chuyển sang JavaScript, rồi chạy trên JavaScript runtime. |
| **Python** | Chủ yếu kiểu động; có thể dùng công cụ kiểm tra chú thích kiểu tĩnh tùy chọn. | Thường biên dịch sang bytecode rồi thực thi qua runtime Python. |
| **C#** | Kiểm tra kiểu tĩnh cùng một số cơ chế động. | Biên dịch qua các biểu diễn trung gian và thực thi bởi runtime thích hợp. |
| **JavaScript** | Chủ yếu kiểu động. | Có runtime sử dụng thông dịch, JIT và tối ưu hóa lúc chạy. |

Việc Python có giai đoạn tạo bytecode **không biến Python thành ngôn ngữ có kiểm tra kiểu tĩnh bắt buộc**. Việc Java chạy trên JVM có JIT **không làm mất hệ thống kiểu tĩnh của Java**.

### 4.2. Sơ đồ các giai đoạn có thể có

```mermaid
flowchart TD
    S["Mã nguồn"] --> P["Phân tích từ vựng và cú pháp"]
    P --> T{"Có bước kiểm tra kiểu tĩnh?"}
    T -->|Có| C["Kiểm tra quan hệ kiểu theo quy tắc ngôn ngữ"]
    T -->|Không hoặc tùy chọn| E["Sinh/chuẩn bị biểu diễn thực thi"]
    C -->|Hợp lệ| E
    C -->|Lỗi| R["Chẩn đoán trước khi chạy mã liên quan"]
    E --> X["Thực thi"]
    X --> D{"Kiểm tra giá trị/kiểu tại runtime"}
    D -->|Được phép| O["Tạo kết quả hoặc tiếp tục"]
    D -->|Vi phạm| F["Lỗi khi chạy"]
```

Sơ đồ là mô hình khái quát. Không phải mọi trình biên dịch đều có đúng từng bước hoặc cùng thứ tự; một số hệ thống thực thi có kiểm tra tĩnh **không bắt buộc**, còn các thao tác runtime có thể được kiểm tra liên tục.

## 5. Có những loại lỗi nào và thường lộ ra khi nào?

Trước khi hỏi “kiểu tĩnh hay động sẽ bắt lỗi”, cần xác định **đó là loại lỗi gì**.

| Loại lỗi | Ví dụ | Thời điểm có thể phát hiện |
| --- | --- | --- |
| **Cú pháp** (*syntax*) | Thiếu dấu đóng hoặc cấu trúc câu lệnh không hợp lệ. | Khi parser xử lý mã nguồn, thường trước khi chạy mã liên quan. |
| **Kiểu tĩnh** | Truyền chuỗi vào tham số được xác định chỉ nhận số. | Khi checker phân tích mã; tùy ngôn ngữ/chế độ. |
| **Kiểu khi chạy** | Gọi phương thức không tồn tại trên giá trị thực tế; cast không hợp lệ. | Khi thao tác tương ứng được thực thi. |
| **Giá trị/tiền điều kiện** | Chia cho 0, chỉ số vượt phạm vi, số lượng âm. | Khi chạy hoặc khi có công cụ phân tích/chứng minh được điều kiện trước đó. |
| **Logic nghiệp vụ** | Cho mượn hai bản khi còn một bản, tính phí sai. | Qua kiểm thử, đặc tả, kiểm chứng hoặc hậu quả trong vận hành. |
| **Tài nguyên/môi trường** | Tệp không tồn tại, mạng timeout, DB không kết nối. | Thường khi truy cập tài nguyên; có thể phát hiện sớm bằng kiểm tra môi trường. |
| **Đồng thời** | Hai request cùng cập nhật làm mất bản ghi. | Khi có lịch xen kẽ thích hợp; có thể phát hiện qua phân tích/kiểm thử đặc thù. |

### 5.1. Lỗi cú pháp không đồng nghĩa lỗi kiểu

```python
# Không phải mã Python hợp lệ:
# if quantity > 0
#     print(quantity)
```

Parser không thể xử lý câu điều kiện thiếu dấu `:`. Đây là **lỗi cú pháp**.

Trong khi:

```python
def f(x):
    return x + 1
```

đúng cú pháp. Nó có thể trả kết quả với `x=2` và gây `TypeError` khi `x="2"`. Vấn đề ở **thao tác trên kiểu thực tế**, không ở việc thiếu dấu câu.

### 5.2. Lỗi kiểu không đồng nghĩa lỗi logic

```python
def tinh_thanh_tien(so_luong: int, don_gia: int) -> int:
    return so_luong + don_gia  # Sai công thức, nhưng cả hai là int.
```

Hàm có thể hoàn toàn phù hợp với chú thích kiểu `int -> int`, nhưng phép cộng là công thức sai nếu mục đích là **nhân số lượng với đơn giá**.

Hệ thống kiểu cơ bản không thể suy ra từ tên hàm rằng phải dùng phép nhân; nó kiểm tra **điều kiện kiểu**, không biết tự động mọi yêu cầu nghiệp vụ.

### 5.3. Phát hiện lỗi sớm là một mục tiêu, không phải bảo đảm tuyệt đối

Nếu một hệ thống kiểu tĩnh đủ thông tin để kết luận chương trình vi phạm một quy tắc kiểu, lỗi có thể được phát hiện trước khi chạy. Nhưng một chương trình **qua được checker** vẫn có thể:

- Lỗi khi dữ liệu ngoài không đúng hợp đồng.
- Sai công thức toán học.
- Truy cập vị trí không tồn tại.
- Gặp dữ liệu `null/None` ở chỗ chưa được kiểm soát.
- Gặp tranh chấp đồng thời hoặc thất bại I/O.

Không nên hiểu “type check pass” là “chương trình đã được chứng minh hoàn toàn đúng”.

## 6. Cơ chế kiểm tra kiểu tĩnh qua ví dụ TypeScript

### 6.1. Hợp đồng kiểu đơn giản

```typescript
function loanCount(quantity: number): number {
  return quantity * 2;
}

const valid = loanCount(3);

// Type error nếu checker hoạt động:
// const invalid = loanCount("3");
```

Trong lời gọi `loanCount("3")`, checker thấy đối số `string` không phù hợp `number`, **không cần gọi hàm**.

Tuy nhiên, chú thích kiểu không bảo đảm giá trị `quantity` là một **số nguyên không âm**: TypeScript `number` bao gồm cả số thực và các giá trị số đặc biệt của JavaScript. Muốn “số bản nguyên và không âm”, cần kiểm tra bổ sung.

### 6.2. Kiểm tra kiểu khi truy cập cấu trúc

```typescript
type Book = {
  id: string;
  title: string;
  available: number;
};

function label(book: Book): string {
  return book.title + " (" + book.available + ")";
}

const book: Book = {
  id: "BK-127",
  title: "Cấu trúc dữ liệu",
  available: 3,
};

const text = label(book);

// Type error: field "available" cần number.
// const wrong: Book = { id: "BK-128", title: "A", available: "3" };
```

Checker có thể phát hiện trường thiếu hoặc trường có kiểu sai tại những vị trí mà hệ thống kiểu biết cấu trúc được yêu cầu.

### 6.3. TypeScript thường không đưa kiểm tra kiểu vào JavaScript đầu ra

Một ví dụ TypeScript:

```typescript
function increment(x: number): number {
  return x + 1;
}
```

Sau khi chuyển sang JavaScript thông thường, thông tin kiểu được xóa ở dạng tương đương:

```javascript
function increment(x) {
  return x + 1;
}
```

Vì vậy nếu một nguồn ngoài gửi chuỗi `"3"` tới hàm JavaScript khi chạy, `"3" + 1` có thể cho `"31"` theo luật JavaScript thay vì số 4. **Chỉ có khai báo kiểu TypeScript không tự biến runtime JavaScript thành một hệ thống xác thực dữ liệu ngoài.**

Lưu ý: công cụ và cài đặt dự án có thể cho phép hoặc chặn sinh file khi phát hiện lỗi kiểu; không được mặc định mọi lỗi TypeScript đều ngăn phát hành/chạy nếu quy trình build không cấu hình ràng buộc đó.

### 6.4. Một lỗi chưa chạy vẫn có thể được báo

```typescript
function rarelyCalled(x: number): number {
  return x * 10;
}

if (false) {
  // Checker vẫn có thể nhận ra kiểu đối số không hợp lệ:
  // rarelyCalled("never");
}
```

Mục tiêu của kiểm tra kiểu tĩnh là phân tích **mã** thay vì chỉ các nhánh đã được kích hoạt trong một lần chạy. Thông báo chính xác còn phụ thuộc cấu hình và khả năng phân tích của checker, nhưng không cần đợi nhánh gây lỗi được thực thi.

## 7. Kiểm tra kiểu động qua ví dụ Python

### 7.1. Tính hợp lệ được quyết định trên đối tượng thực tế

```python
def cong(a, b):
    return a + b


assert cong(2, 3) == 5
assert cong("BK-", "127") == "BK-127"

try:
    cong(2, "3")
except TypeError:
    pass
else:
    raise AssertionError("Phải có lỗi kiểu")
```

Hàm `cong` có thể dùng được với nhiều kiểu hỗ trợ `+`. Khi nhận cặp `int` và `str`, runtime từ chối phép toán.

Đây là hình thức **đa hình dựa trên thao tác** thường gắn với phong cách *duck typing*: điều quan trọng là đối tượng hỗ trợ hành vi cần dùng, không nhất thiết phải kế thừa đúng một lớp định danh.

### 7.2. Duck typing vừa linh hoạt vừa cần hợp đồng

```python
def tong_do_dai(cac_gia_tri):
    tong = 0
    for x in cac_gia_tri:
        tong += len(x)
    return tong


assert tong_do_dai(["A", "BC"]) == 3
assert tong_do_dai([(1, 2), [3]]) == 3
```

Hàm không yêu cầu phần tử nhất thiết là `str`; nó yêu cầu chúng hỗ trợ `len` cho kết quả thích hợp.

Nhưng nếu phần tử là số nguyên `10`, `len(10)` gây `TypeError` khi thực thi. Tính linh hoạt không đồng nghĩa thao tác có nghĩa với mọi loại dữ liệu.

### 7.3. Chỉ một nhánh mới chứa lỗi

```python
def chuyen_doi(x, su_dung: bool):
    if su_dung:
        return x + 1
    return 0


assert chuyen_doi("sai-kieu", False) == 0

# Gọi chuyen_doi("sai-kieu", True) sẽ gây TypeError.
```

Với `su_dung=False`, runtime không đi vào phép cộng gây lỗi. Một lần chạy thành công **không chứng minh** nhánh còn lại cũng hợp lệ.

### 7.4. Kiểm tra tường minh khi chạy

```python
def tang_so_ban(quantity: object) -> int:
    if type(quantity) is not int:
        raise TypeError("quantity phải là số nguyên Python")
    if quantity < 0:
        raise ValueError("quantity không được âm")
    return quantity + 1


assert tang_so_ban(3) == 4
```

Ở đây việc dùng `type(quantity) is int` là lựa chọn có chủ đích: trong Python, `bool` là một lớp con của `int`, nên `isinstance(True, int)` trả True. Với hợp đồng số lượng, ta thường **không muốn** `True` được hiểu thành 1 bản sách.

Kiểm tra `type(...) is int` là lựa chọn nghiêm ngặt cho kiểu `int` dựng sẵn; nếu nghiệp vụ chấp nhận các kiểu số nguyên khác, cần thiết kế quy tắc khác thay vì áp dụng máy móc.

### 7.5. Kiểm tra động có thể được thực hiện chủ động ở ranh giới

Không bắt buộc đợi `TypeError` xảy ra sâu trong thuật toán. Một chương trình kiểu động có thể kiểm tra:

1. Kiểu và cấu trúc ngay khi nhận dữ liệu.
2. Giá trị hợp lệ theo nghiệp vụ.
3. Quyền và tham chiếu tới đối tượng tồn tại.
4. Những bất biến trước khi cập nhật.

Nhờ vậy lỗi dữ liệu có thể được phát hiện **rất sớm ở thời điểm chạy**, trước khi gây tác dụng phụ trong hệ thống.

## 8. Chú thích kiểu Python không tự kiểm tra tham số khi chạy

Python hỗ trợ **type hints** (*chú thích kiểu*) để con người, IDE và những công cụ như mypy hoặc Pyright có thể phân tích chương trình.

```python
def add_one(quantity: int) -> int:
    return quantity + 1


assert add_one(3) == 4
```

Chú thích `quantity: int` và `-> int` thể hiện hợp đồng dự kiến. Nhưng runtime Python thông thường **không tự chặn lời gọi** chỉ vì đối số không khớp annotation:

```python
def echo(quantity: int) -> int:
    return quantity  # Không có kiểm tra kiểu tự động ở đây.


assert echo("3") == "3"
```

Lời gọi `echo("3")` không thực hiện phép toán bắt buộc số nguyên và có thể trả về chuỗi. Dù annotation ghi `-> int`, runtime không tự chuyển hoặc từ chối chuỗi.

### 8.1. Hai tầng kiểm tra tách biệt

Một dự án Python có thể chọn:

| Tầng | Công cụ hoặc cơ chế | Nó làm gì? |
| --- | --- | --- |
| Phân tích trước chạy | mypy, Pyright hoặc checker tương đương. | Phát hiện một số quan hệ kiểu không nhất quán trong mã được phân tích. |
| Thực thi | Runtime Python. | Thực hiện phép toán dựa trên các đối tượng thực tế; có thể phát sinh `TypeError`. |
| Xác thực ranh giới | Kiểm tra thủ công hoặc thư viện schema. | Xác định dữ liệu ngoài phù hợp hợp đồng hay không. |
| Kiểm thử | Unit/property/integration tests. | Kiểm tra kết quả nghiệp vụ, tác dụng phụ và trường hợp biên. |

Các tầng bổ trợ nhau. Viết annotation **mà không chạy checker** không đồng nghĩa đang có bước kiểm tra kiểu tĩnh trong quy trình phát triển.

### 8.2. Ví dụ checker có thể phát hiện

```python
def tinh_tong(quantity: int, unit_price: int) -> int:
    return quantity * unit_price


# Checker tĩnh thường cảnh báo tại lời gọi này:
# total = tinh_tong("3", 120_000)
```

Nhưng nếu dữ liệu đến từ `json.loads`, kiểu được mô tả quá rộng hoặc có chứa `Any`, checker có thể không đủ bằng chứng để biết giá trị runtime chính xác. Cần xác thực khi nhận dữ liệu.

### 8.3. Chú thích kiểu không giống ràng buộc runtime

```python
from dataclasses import dataclass


@dataclass
class Book:
    title: str
    copies: int


book = Book(title="Thuật toán", copies="3")
assert book.copies == "3"
```

`dataclass` mặc định không tự thực thi đầy đủ quy tắc kiểu từ annotation. Có thể bổ sung `__post_init__` hoặc dùng thư viện xác thực với hợp đồng rõ ràng; lúc đó **cơ chế kiểm tra bổ sung**, chứ không phải annotation đơn thuần, mới bảo vệ dữ liệu khi chạy.

### 8.4. Python là ví dụ của kiểu kiểm tra tăng dần (*gradual typing*)

Chương trình có thể bắt đầu với mã động rồi dần thêm annotation vào những phần quan trọng. Checker phân tích các phần mà nó biết kiểu và chấp nhận những vùng chưa có thông tin đầy đủ theo chính sách tương ứng.

Điều này giúp áp dụng kiểm tra tĩnh từng bước, nhưng mức bảo đảm phụ thuộc **độ phủ annotation**, **chế độ nghiêm ngặt** và những chỗ dựa vào kiểu không xác định.

## 9. Suy luận kiểu không đồng nghĩa kiểu động

**Suy luận kiểu** (*type inference*) là việc công cụ suy ra kiểu từ biểu thức và ngữ cảnh, thay vì yêu cầu người lập trình khai báo mọi kiểu bằng tay.

Trong TypeScript:

```typescript
const quantity = 3;       // Checker có thể suy ra kiểu số phù hợp.
const bookId = "BK-127";  // Có thông tin kiểu chuỗi/literal.

// Checker báo lỗi vì cộng number với string không cho
// ra kết quả number theo hợp đồng kiểu nếu khai báo rõ:
// const nextQuantity: number = quantity + bookId;
```

Trong Java:

```java
var quantity = 3; // Biến cục bộ được suy luận là int.
// quantity = "three"; // Lỗi biên dịch: không thể gán String cho int.
```

Từ khóa `var` trong ví dụ Java **không biến biến thành kiểu động**. Trình biên dịch suy ra kiểu tại chỗ khai báo, rồi áp dụng quy tắc kiểu tĩnh cho những phép gán tiếp theo.

### 9.1. Tường minh và suy luận là một trục khác

| Câu hỏi | Các khả năng |
| --- | --- |
| Kiểm tra kiểu lúc nào? | Trước khi chạy (tĩnh), khi chạy (động), hoặc kết hợp. |
| Kiểu được viết ra sao? | Tường minh, suy luận, hoặc kết hợp. |
| Mã được thực thi ra sao? | Biên dịch trước, thông dịch, bytecode, JIT hoặc kết hợp. |

Một ngôn ngữ có thể **suy luận kiểu mạnh mẽ mà vẫn kiểm tra tĩnh**. Việc thiếu chữ `int` cạnh mỗi biến **không đủ** để kết luận chương trình dùng kiểu động.

### 9.2. Suy luận không có nghĩa đoán đúng ý định nghiệp vụ

```typescript
const quantity = 3;
const unitPrice = 120000;
const total = quantity + unitPrice; // Kiểu number hợp lệ.
```

Checker có thể suy ra `total` là `number`. Nhưng nếu muốn tính thành tiền, công thức phải là `quantity * unitPrice`. Suy luận kiểu bảo vệ tính tương thích toán tử, không tự đoán phép tính cần dùng.

## 10. Kiểu danh nghĩa, kiểu cấu trúc và khả năng tương thích

Các hệ thống kiểu khác nhau định nghĩa “hai giá trị có cùng kiểu hay không” bằng những tiêu chí khác nhau.

### 10.1. Kiểu danh nghĩa (*nominal typing*)

Một mô hình kiểu danh nghĩa dùng **tên khai báo và quan hệ kế thừa/thực thi giao diện** để xác định tính tương thích.

Ví dụ Java:

```java
class BookId {
    final String value;
    BookId(String value) { this.value = value; }
}

class UserId {
    final String value;
    UserId(String value) { this.value = value; }
}

// BookId id = new UserId("U-01"); // Không tương thích kiểu.
```

Dù cả `BookId` và `UserId` đều chứa một chuỗi, chúng là hai lớp khác nhau và không tự động có quan hệ gán được cho nhau.

Điều này có thể ngăn việc truyền nhầm **ID người dùng** vào vị trí cần **ID đầu sách**.

### 10.2. Kiểu cấu trúc (*structural typing*)

Một hệ thống kiểu cấu trúc quan tâm tới **những thành phần mà giá trị có**, thay vì chỉ tên khai báo.

Ví dụ TypeScript:

```typescript
type HasId = { id: string };

type Book = {
  id: string;
  title: string;
};

function printId(value: HasId): string {
  return value.id;
}

const book: Book = { id: "BK-127", title: "Thuật toán" };
printId(book); // Hợp lệ về cấu trúc: Book có id: string.
```

Kiểu cấu trúc có lợi khi nhiều đối tượng khác nhau cùng hỗ trợ một giao diện thao tác. Nhưng nếu cả `BookId` và `UserId` chỉ là alias của `string`, checker có thể không phân biệt chúng; dự án có thể cần **kiểu nhãn (branded type)**, wrapper hoặc chiến lược định danh khác.

### 10.3. Kiểu cấu trúc không chứng minh dữ liệu có đúng nguồn

Hai object đều có trường `id: string` chưa chắc là cùng loại thực thể nghiệp vụ. Một mã đầu sách và mã người dùng có thể cùng cấu trúc chuỗi nhưng khác ý nghĩa.

Hệ thống kiểu có thể được thiết kế để phân biệt **ngữ nghĩa danh tính**, nhưng phải biểu đạt điều đó trong kiểu/hợp đồng, không mong checker tự suy từ tên biến.

## 11. Kiểu hợp (*union*) và thu hẹp kiểu (*type narrowing*)

Một giá trị thực tế có thể thuộc **một trong nhiều loại**. Kiểu hợp giúp biểu diễn điều đó:

```typescript
function formatId(id: string | number): string {
  if (typeof id === "number") {
    return id.toString();
  }
  return id.toUpperCase();
}
```

Ở nhánh `typeof id === "number"`, checker biết `id` là `number`; ở nhánh còn lại, nó biết `id` là `string` trong phạm vi đã phân tích. Quá trình thu hẹp từ một kiểu rộng sang kiểu cụ thể dựa trên điều kiện được gọi là **type narrowing**.

### 11.1. Vì sao không thể gọi mọi phương thức trên union?

```typescript
function unsafe(id: string | number): string {
  // Không hợp lệ nếu không thu hẹp:
  // return id.toUpperCase();
  return String(id);
}
```

`toUpperCase` không được định nghĩa cho `number`. Checker từ chối lời gọi trên union khi không có bằng chứng rằng giá trị là chuỗi, nhờ đó giảm khả năng lỗi lúc chạy.

### 11.2. Kiểu kết quả mô tả thành công và thất bại

Thay vì hàm luôn trả đối tượng Book hoặc ném lỗi ngầm, ta có thể biểu diễn kết quả thành hai nhánh:

```typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

type Book = { id: string; title: string };

function describe(result: Result<Book>): string {
  if (result.ok) {
    return result.value.title;
  }
  return "Lỗi: " + result.error;
}
```

Trường `ok` là **nhãn phân biệt** (*discriminant*), giúp checker xác định nhánh kết quả. Cách này biểu diễn rõ những trường hợp dự kiến như “không tìm thấy sách”, thay vì dùng một kiểu kết quả không nói gì về thất bại.

### 11.3. Thu hẹp dựa trên kiểm tra thực tế nhưng vẫn có giới hạn

Các điều kiện kiểm tra khi chạy như `typeof` hoặc `instanceof` có thể cung cấp bằng chứng cho checker. Tuy nhiên nếu đối tượng bị sửa bất ngờ qua một alias khác hoặc checker cho phép một kiểu chuyển không an toàn, lập luận có thể không còn đúng ở runtime.

Trong mã nhiều tác dụng phụ hoặc làm việc với dữ liệu mutable dùng chung, nên giảm thời gian giữa **kiểm tra** và **sử dụng**, kiểm soát quyền sở hữu và giữ bất biến.

## 12. `null`, `None` và lỗi “có thể không có giá trị”

Một kiểu đối tượng có thể có hoặc không có giá trị là nguồn lỗi rất phổ biến:

```python
def tim_ten_sach(ma: str) -> str | None:
    if ma == "BK-127":
        return "Nhập môn thuật toán"
    return None


ten = tim_ten_sach("BK-999")

# Nếu gọi ten.upper() khi ten is None, Python gây AttributeError.
```

### 12.1. Python dùng kiểm tra tường minh

```python
ten = tim_ten_sach("BK-999")

if ten is None:
    thong_bao = "Không tìm thấy"
else:
    thong_bao = ten.upper()

assert thong_bao == "Không tìm thấy"
```

Nếu dùng annotation `str | None` và một checker thích hợp, công cụ có thể cảnh báo khi gọi phương thức chuỗi trước khi loại trừ `None`.

### 12.2. TypeScript với `strictNullChecks`

Khi bật `strictNullChecks`, TypeScript phân biệt `string` và `string | null`:

```typescript
function findTitle(id: string): string | null {
  return id === "BK-127" ? "Thuật toán" : null;
}

const title = findTitle("BK-999");

// Với strictNullChecks, dòng dưới không an toàn:
// title.toUpperCase();

const shown = title === null ? "Không thấy" : title.toUpperCase();
```

Nếu cấu hình tắt các kiểm tra null phù hợp, checker có thể cho phép thao tác vốn rủi ro. **Mức bảo đảm phụ thuộc cấu hình**, không chỉ việc tệp có đuôi `.ts`.

### 12.3. “Không có” khác với các giá trị hợp lệ

Với số lượng sách, `0` có nghĩa **đã biết không còn bản**. Nó khác `None`/`null` có thể dùng để biểu thị **chưa biết**, **chưa đo** hoặc **không áp dụng** tùy hợp đồng.

```python
def hien_thi_so_luong(n: int | None) -> str:
    if n is None:
        return "Chưa kiểm kê"
    return str(n)


assert hien_thi_so_luong(0) == "0"
assert hien_thi_so_luong(None) == "Chưa kiểm kê"
```

Không nên dùng `n or 10` trong Python để mặc định số lượng vì số 0 là falsy và sẽ bị thay bằng 10.

### 12.4. Kiểu null-safe không giải quyết mọi dữ liệu lỗi

Một kiểu không chứa `null` vẫn có thể nhận đối tượng **sai cấu trúc từ nguồn ngoài** nếu code dùng ép kiểu không an toàn hoặc bỏ qua xác thực.

Vì vậy, bảo vệ null hữu ích nhưng không thay thế việc kiểm tra **schema, miền giá trị, định danh tồn tại và phân quyền**.

## 13. Generic và đa hình tham số

**Generic** cho phép biểu diễn một thuật toán hoặc container làm việc với nhiều kiểu mà vẫn giữ **quan hệ giữa các kiểu**.

Ví dụ TypeScript:

```typescript
function first<T>(items: T[]): T | undefined {
  return items[0];
}

const firstNumber = first([2, 4, 6]);
const firstString = first(["A", "B"]);
```

Kiểu `T` biểu thị một kiểu chưa biết cụ thể nhưng **được dùng nhất quán** trong chữ ký. Khi truyền mảng số, checker suy ra `T` là số; khi truyền mảng chuỗi, `T` là chuỗi.

Trả `T | undefined` vì danh sách có thể rỗng. Đây là **một lựa chọn chữ ký an toàn hơn** so với cam kết luôn trả `T` trong khi không kiểm tra đầu vào rỗng.

### 13.1. Generic trong Python

```python
from typing import TypeVar

T = TypeVar("T")


def first_or_none(items: list[T]) -> T | None:
    return items[0] if items else None


assert first_or_none([2, 4]) == 2
assert first_or_none(["A", "B"]) == "A"
assert first_or_none([]) is None
```

Đây là một chữ ký hữu ích cho công cụ kiểm tra kiểu Python. Runtime không tự từ chối mọi cách gọi không khớp annotation nếu thân hàm có thể thực thi được với đối số thực tế.

### 13.2. Generic khác kiểu `Any`

Với generic `T`, công cụ có thể theo dõi quan hệ “đầu vào chứa T thì đầu ra là T hoặc không có”. Với kiểu quá rộng như `Any`, nhiều thao tác được chấp nhận mà không còn chứng minh quan hệ cụ thể nào giữa các vị trí.

Chọn generic khi **những vị trí trong chữ ký có ràng buộc cùng kiểu**; chọn kiểu linh hoạt khi thật sự cần nhưng phải hiểu mức bảo đảm giảm đi.

### 13.3. Kiểu tổng quát không chứng minh điều kiện trên giá trị

`first_or_none([1,2,3])` trả số nguyên theo chữ ký, nhưng hệ thống kiểu không tự chứng minh “danh sách có ít nhất một phần tử”. Một số ngôn ngữ/thư viện cung cấp kiểu `NonEmptyList` hoặc các cơ chế khác để diễn đạt điều ấy.

Độ mạnh của kiểm tra phụ thuộc khả năng **biểu diễn bất biến trong kiểu**, không chỉ có hay không dùng generic.

## 14. `Any`, `unknown`, ép kiểu và những lối thoát kiểm tra

### 14.1. `Any` trong TypeScript

```typescript
let raw: any = "3";

// Kiểm tra tĩnh có thể không chặn phép dùng không an toàn:
const value: number = raw;
```

`any` chủ động giảm hoặc bỏ qua nhiều kiểm tra kiểu. Khi dùng nó, checker không còn đủ cơ sở để bảo đảm `value` thực sự là số tại runtime.

Một chương trình có đuôi `.ts` nhưng lan truyền `any` khắp các tầng vẫn có thể gặp rất nhiều lỗi kiểu lúc chạy.

### 14.2. `unknown` đòi kiểm tra trước khi sử dụng

```typescript
function parseQuantity(raw: unknown): number {
  if (typeof raw !== "number") {
    throw new TypeError("quantity phải là số");
  }
  if (!Number.isInteger(raw) || raw < 0) {
    throw new RangeError("quantity phải là số nguyên không âm");
  }
  return raw;
}

const quantity = parseQuantity(3);
```

Giá trị `unknown` có thể thuộc bất kỳ kiểu nào, nhưng checker **không cho dùng tùy tiện** như một số hoặc chuỗi trước khi kiểm tra. Điều này hữu ích tại ranh giới dữ liệu chưa tin cậy.

### 14.3. Ép kiểu tĩnh không tự kiểm tra runtime

```typescript
type Book = { id: string; title: string };

// Không nên coi đây là xác thực JSON:
// const book = externalValue as Book;
```

Một phép `as Book` trong TypeScript chủ yếu hướng dẫn checker cách diễn giải kiểu. Nó **không tự chèn mã** để kiểm tra thực tế đối tượng có trường `id` và `title` kiểu chuỗi khi chạy.

Nếu nguồn dữ liệu ngoài không đáng tin, dùng **hàm kiểm tra hoặc thư viện validator** thực sự chạy, và chỉ chuyển dữ liệu vào vùng đã xác nhận sau khi kiểm tra.

### 14.4. Kiểm tra tĩnh có những giả định về thế giới ngoài

Checker có thể tin:

- Khai báo kiểu của một thư viện.
- Chữ ký mà người viết đã gán cho một hàm.
- Kiểu dữ liệu sau phép ép kiểu.
- Những giả định về object đã được kiểm tra.

Nếu khai báo sai, hoặc runtime trả dữ liệu không đúng hợp đồng, chương trình có thể lỗi dù checker trước đó thông qua. Đây là **lỗ hổng thông tin giữa mô hình kiểu và giá trị thực tế**, không phải bằng chứng mọi kiểm tra tĩnh đều vô ích.

## 15. Ngôn ngữ kiểu tĩnh vẫn có lỗi kiểu lúc chạy

Nhiều ngôn ngữ có kiểm tra kiểu tĩnh **vẫn cần kiểm tra khi thực thi** vì kiểu thực tế của đối tượng có thể chỉ được biết lúc đó, hoặc vì phép toán dùng dữ liệu ngoài.

### 15.1. Java và downcast

```java
Object value = "BK-127";

if (value instanceof String) {
    String bookId = (String) value;
    System.out.println(bookId.length());
}
```

Kiểu tĩnh của `value` là `Object`. Thực tế nó đang tham chiếu một `String`. Kiểm tra `instanceof` cung cấp bằng chứng để thực hiện cast hợp lệ.

Nếu thực hiện cast sai:

```java
Object value = Integer.valueOf(3);
// Dòng này biên dịch được theo luật cast nhưng sẽ ném
// ClassCastException khi chạy:
// String bookId = (String) value;
```

Trình biên dịch biết một phép cast **có thể** hợp lệ về mặt kiểu khai báo nhưng không biết chắc object thực tế thuộc lớp đích khi chạy. JVM thực hiện kiểm tra tương ứng.

### 15.2. Java vẫn có thể lỗi null và giới hạn mảng

```java
String title = null;
// title.length();  // NullPointerException khi chạy.

int[] counts = {1, 2, 3};
// int x = counts[10]; // ArrayIndexOutOfBoundsException khi chạy.
```

Java có kiểu tĩnh không đồng nghĩa mọi thao tác được bảo đảm không lỗi khi thực thi. Null, chỉ số ngoài biên, I/O và nhiều điều kiện phụ thuộc giá trị vẫn cần kiểm tra hoặc xử lý.

### 15.3. Một số kiểm tra runtime bảo vệ bất biến riêng

Ví dụ Java có kiểm tra kiểu mảng tại runtime đối với những phép gán nhất định. Cơ chế đó giúp từ chối việc đặt object sai lớp vào mảng, dù khai báo và quan hệ kiểu có thể cho phép một đường thao tác ở thời điểm biên dịch.

Như vậy, “kiểu tĩnh” không có nghĩa “runtime không bao giờ kiểm tra kiểu”. Cách kết hợp các bước là lựa chọn thiết kế của ngôn ngữ và trình chạy.

### 15.4. Khác biệt giữa lỗi an toàn kiểu và lỗi nghiệp vụ

`ClassCastException` có thể là lỗi kiểu khi chạy. Nhưng một giao dịch tạo hai phiếu mượn cho một bản sách dù tất cả giá trị đều có kiểu hợp lệ là **lỗi bất biến nghiệp vụ**, không phải lỗi cast.

Để kết luận chương trình đúng, phải xem cả **kiểu, giá trị, trạng thái và điều kiện hệ thống**.

## 16. Ranh giới tin cậy: kiểu khai báo không tự xác thực JSON

Dữ liệu đi qua **mạng, tệp, hệ thống khác hoặc thông tin người dùng nhập** thường xuất phát từ nơi mà checker của chương trình không thể bảo đảm cấu trúc thực tế.

Ví dụ, một server TypeScript có thể định nghĩa:

```typescript
type LoanRequest = {
  bookId: string;
  quantity: number;
};
```

Nhưng một client vẫn có thể gửi:

```json
{
  "bookId": "BK-127",
  "quantity": "3"
}
```

Không thể suy từ chữ ký `LoanRequest` rằng mọi byte JSON nhận được **đã có đúng kiểu**. Cần kiểm tra giá trị thực tế sau khi parse.

### 16.1. Xác thực đầu vào TypeScript bằng `unknown`

```typescript
type LoanRequest = {
  bookId: string;
  quantity: number;
};

function parseLoanRequest(value: unknown): LoanRequest {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new TypeError("Yêu cầu phải là một object");
  }

  if (!("bookId" in value) || !("quantity" in value)) {
    throw new TypeError("Thiếu trường bắt buộc");
  }

  const bookId = value.bookId;
  const quantity = value.quantity;

  if (typeof bookId !== "string" || bookId.trim() === "") {
    throw new TypeError("bookId phải là chuỗi không rỗng");
  }
  if (typeof quantity !== "number" ||
      !Number.isInteger(quantity) || quantity < 1 || quantity > 5) {
    throw new RangeError("quantity phải là số nguyên từ 1 đến 5");
  }

  return { bookId, quantity };
}

const checked = parseLoanRequest({
  bookId: "BK-127",
  quantity: 3,
});
```

Phân tách rõ:

1. Giá trị được nhận ban đầu là `unknown`.
2. Kiểm tra runtime xác định object và các trường tồn tại.
3. Kiểm tra kiểu trường và **miền giá trị**.
4. Chỉ sau đó tạo `LoanRequest` để dùng trong phần còn lại của chương trình.

Trong ứng dụng thật, cần cân nhắc chuẩn hóa mã, giới hạn độ dài chuỗi, trường không được phép, kích thước payload và các điều kiện bảo mật. Hàm trên là ví dụ nhỏ về nguyên lý xác thực, **không phải validator hoàn chỉnh cho mọi loại JSON**.

### 16.2. Python: `json.loads` không biết hợp đồng nghiệp vụ

```python
import json

raw = '{"book_id": "BK-127", "quantity": "3"}'
data = json.loads(raw)

assert data["quantity"] == "3"
assert type(data["quantity"]) is str
```

Parser JSON xác định **cú pháp JSON hợp lệ** và tạo giá trị Python tương ứng. Nó **không thể tự biết** hệ thống thư viện yêu cầu `quantity` là số nguyên từ 1 đến 5.

Một hàm xác thực tường minh:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class LoanRequest:
    book_id: str
    quantity: int


def parse_loan_request(value: object) -> LoanRequest:
    if not isinstance(value, dict):
        raise TypeError("Yêu cầu phải là JSON object")

    book_id = value.get("book_id")
    quantity = value.get("quantity")

    if not isinstance(book_id, str) or not book_id.strip():
        raise ValueError("book_id phải là chuỗi không rỗng")
    if type(quantity) is not int:
        raise TypeError("quantity phải là số nguyên")
    if not 1 <= quantity <= 5:
        raise ValueError("quantity phải trong [1, 5]")

    return LoanRequest(book_id=book_id, quantity=quantity)


assert parse_loan_request(
    {"book_id": "BK-127", "quantity": 3}
) == LoanRequest("BK-127", 3)
```

Ở đây dùng `type(quantity) is int` để **không nhận Boolean** như số lượng, vì Python có `isinstance(True, int) == True`. Một số validator thực tế có chế độ **chuyển đổi tự động** chuỗi `"3"` thành số 3; việc chọn chấp nhận hay từ chối là quyết định hợp đồng cần nêu rõ.

### 16.3. Chuyển kiểu không phải lúc nào cũng là xác thực

```python
assert int("3") == 3
```

Việc chuyển từ chuỗi sang số có thể hợp lý trong giao diện nhập liệu. Nhưng nếu hợp đồng API quy định trường phải là **JSON number**, tự động chuyển đổi chuỗi có thể che giấu lỗi của client và khiến các thành phần khác nhau diễn giải dữ liệu khác nhau.

Hãy quyết định rõ:

- Hệ thống **từ chối** dữ liệu không đúng kiểu gốc?
- Hay hệ thống **chuẩn hóa** những kiểu đầu vào được cho phép?
- Nếu chuẩn hóa, có công bố quy tắc và kiểm thử các trường hợp mơ hồ không?

Không nên để ngôn ngữ tự ép kiểu quyết định thay một chính sách nghiệp vụ chưa được phát biểu.

### 16.4. Xác thực không đồng nghĩa phân quyền

Một `LoanRequest` có `bookId` đúng định dạng và `quantity=2` vẫn có thể bị từ chối nếu:

- Tài khoản không có quyền mượn.
- Đầu sách không tồn tại hoặc đã ngừng lưu hành.
- Không còn đủ bản khả dụng.
- Người dùng vượt hạn mức.

Những điều kiện này đòi hỏi kiểm tra **nguồn trạng thái có thẩm quyền** và cơ chế cập nhật an toàn. Không thể suy ra chúng chỉ từ kiểu `string` và `number`.

## 17. Dữ liệu qua API, cơ sở dữ liệu và hệ thống phân tán

### 17.1. Truyền dữ liệu qua mạng

Một kiểu trong chương trình không tự được truyền qua đường mạng cùng đối tượng. Bên gửi phải **tuần tự hóa** dữ liệu; bên nhận phải **phân tích và diễn giải lại** theo giao thức.

Ví dụ quy trình:

```text
Client tạo LoanRequest theo kiểu của client
    |
    v
Tuần tự hóa thành JSON bytes
    |
    v
HTTP / mạng / proxy
    |
    v
Server parse JSON thành giá trị runtime
    |
    v
Xác thực schema và miền giá trị
    |
    v
Kiểm tra quyền, tồn kho và bất biến
    |
    v
Ghi giao dịch hoặc trả lỗi nghiệp vụ
```

Kiểu phía client có thể giúp phát hiện lỗi **trong mã client**, nhưng bên server phải bảo vệ mình ngay cả khi client sai, cũ, bị sửa hoặc không đáng tin.

### 17.2. Một schema có nhiều lớp ràng buộc

Với lượt mượn sách:

| Lớp | Điều kiện cần kiểm tra | Ví dụ thất bại |
| --- | --- | --- |
| Cú pháp | Payload là JSON hợp lệ. | Thiếu dấu ngoặc kép. |
| Hình dạng/schema | `bookId` là chuỗi; `quantity` là số. | `"quantity": "3"`. |
| Miền giá trị | Số lượng là số nguyên từ 1 đến 5. | `"quantity": -2` hoặc `3.5`. |
| Tham chiếu | `bookId` tồn tại và còn hiệu lực. | Mã sách đã bị xóa. |
| Quyền | Người gọi có quyền mượn. | Tài khoản đang khóa. |
| Bất biến đa bản ghi | Không tạo nhiều phiếu hơn số bản khả dụng. | Hai yêu cầu cùng mượn bản cuối. |
| Hậu điều kiện | Ghi phiếu, cập nhật nguồn trạng thái nhất quán. | Trừ tồn kho nhưng chưa tạo phiếu. |

Một chương trình được checker tĩnh chấp nhận vẫn có thể vi phạm những tầng cuối.

### 17.3. Cơ sở dữ liệu có hệ thống kiểu và ràng buộc riêng

Một cơ sở dữ liệu quan hệ thường có loại cột như integer, text, timestamp, và các ràng buộc như:

```sql
CREATE TABLE loans (
    loan_id VARCHAR(32) PRIMARY KEY,
    book_id VARCHAR(32) NOT NULL,
    quantity INTEGER NOT NULL,
    CHECK (quantity BETWEEN 1 AND 5)
);
```

Đây là mô hình minh họa. Cơ sở dữ liệu có thể kiểm tra **kiểu/miền giá trị khi ghi**, độc lập với kiểu ở ngôn ngữ ứng dụng. Những hệ quản trị khác nhau có quy tắc ép kiểu, mức nghiêm ngặt và thời điểm kiểm tra ràng buộc khác nhau.

**Không nên chỉ kiểm tra ở giao diện.** Một tiến trình nhập dữ liệu, migration hoặc dịch vụ khác có thể ghi trực tiếp vào cùng cơ sở dữ liệu. Ràng buộc tại nguồn lưu trữ giúp bảo vệ toàn vẹn dù ứng dụng phía trên bị lỗi.

### 17.4. Kiểu đúng không giải quyết tranh chấp đồng thời

Giả sử hai request đều nhận:

```json
{"bookId": "BK-127", "quantity": 1}
```

Cả hai đều đúng schema và hợp lệ trong phạm vi kiểu. Nếu kho chỉ còn một bản, việc **kiểm tra tồn kho và tạo phiếu** phải phối hợp trong giao dịch hoặc cơ chế tương đương để không cho cả hai cùng thành công.

Lỗi này **không phải** do dữ liệu có kiểu sai; nó là lỗi về trạng thái và lịch thực thi.

## 18. Hệ thống kiểu bảo đảm tới đâu?

Một chương trình được kiểm tra kiểu tĩnh thành công thường có một tập bảo đảm **theo mô hình và giả định của checker**. Mức bảo đảm khác nhau giữa các ngôn ngữ và chế độ.

### 18.1. Tính đúng kiểu không phải tính đúng toàn bộ

Xét:

```typescript
function discountedTotal(quantity: number, price: number): number {
  return quantity + price; // Đúng kiểu; sai nếu nghiệp vụ cần nhân.
}
```

Checker có thể chấp nhận vì cộng hai số trả số. Nhưng nếu quy tắc nghiệp vụ là “thành tiền = số lượng × đơn giá”, hàm sai.

Hệ thống kiểu thông thường không chứng minh:

- Công thức nghiệp vụ chính xác.
- Thuật toán trả kết quả tối ưu.
- Chương trình kết thúc với mọi đầu vào.
- Không có race condition.
- Không có lỗi cấu hình hoặc I/O.

### 18.2. Checker có thể phải bảo thủ

Giả sử một đoạn chương trình sử dụng cấu trúc dữ liệu rất động. Một bộ kiểm tra tĩnh có thể **từ chối một chương trình thực tế chạy an toàn**, vì không đủ bằng chứng để xác nhận nó.

Ví dụ TypeScript:

```typescript
function process(x: string | number): number {
  // Dòng dưới không được chấp nhận nếu chưa chứng minh x là number:
  // return x * 2;
  return typeof x === "number" ? x * 2 : Number(x) * 2;
}
```

Nhánh kiểm tra có thể diễn đạt rõ điều kiện cho phép nhân số. Tuy nhiên nhánh chuyển chuỗi bằng `Number(x)` có thể cho `NaN` nếu đầu vào không chuyển được; checker biết kết quả có kiểu `number` nhưng **chưa biết đó có phải số hữu hạn hợp lệ**.

### 18.3. Kiểm tra tĩnh có thể có “lối thoát”

Một số hệ thống cung cấp `any`, cast không được kiểm tra, lời gọi mã native, phản xạ hoặc cơ chế tương tự. Những lối thoát này tăng khả năng biểu đạt nhưng làm giảm bảo đảm nếu dùng sai.

Mức bảo đảm của một chương trình phải xét:

1. Quy tắc kiểu của ngôn ngữ.
2. Các vùng không được kiểm tra hoặc kiểm tra không nghiêm ngặt.
3. Những giả định về thư viện và mã bên ngoài.
4. Dữ liệu runtime thực tế.

### 18.4. Soundness: không nên dùng như một nhãn chung chung

Trong lý thuyết ngôn ngữ, **tính đúng đắn của hệ thống kiểu** (*type soundness*) thường được nghiên cứu dưới những định lý hình thức, chẳng hạn chương trình được gán kiểu hợp lệ sẽ không rơi vào **một lớp trạng thái sai kiểu nhất định** theo ngữ nghĩa đã định.

Điều này đòi hỏi phát biểu:

- Ngôn ngữ con và những phép toán nào được xét.
- Hệ thống kiểu có quy tắc gì.
- Ngữ nghĩa thực thi là gì.
- “Không sai kiểu” nghĩa cụ thể là gì.

Không thể chuyển câu “hệ thống kiểu sound” thành “chương trình không thể crash, không thể sai logic hoặc không thể gặp lỗi môi trường”. Một định lý kiểu chỉ bảo đảm **thuộc tính mà nó thực sự chứng minh**.

### 18.5. Không thể tự động chứng minh mọi tính chất tùy ý

Trong ngôn ngữ đủ biểu đạt, nhiều câu hỏi về hành vi chương trình không thể được quyết định chính xác cho mọi chương trình bằng một thuật toán tổng quát. Vì vậy checker thực tế phải chọn **tập tính chất có thể kiểm tra**, đôi khi chấp nhận một số chương trình không an toàn qua lối thoát hoặc từ chối một số chương trình thực tế an toàn vì thiếu bằng chứng.

Đây là lý do **kiểm tra kiểu, phân tích tĩnh, kiểm thử và chứng minh hình thức** là các công cụ bổ sung, mỗi công cụ có phạm vi riêng.

## 19. Kiểm tra kiểu không đồng nghĩa kiểm tra “mạnh hay yếu”

Các mô tả “kiểu mạnh” (*strong typing*) và “kiểu yếu” (*weak typing*) được dùng không nhất quán trong nhiều tài liệu. Người viết có thể dùng chúng để nói về:

- Mức cho phép chuyển đổi kiểu ngầm.
- Khả năng thực hiện thao tác trên bit/vùng nhớ mà không kiểm tra.
- Mức hệ thống kiểu ngăn biểu diễn không hợp lệ.
- Mức độ nghiêm ngặt của một trình kiểm tra.

Vì không có một trục duy nhất được mọi ngôn ngữ thống nhất, **nên nói rõ cơ chế cụ thể** thay vì chỉ gọi một ngôn ngữ là “mạnh” hay “yếu”.

### 19.1. Ví dụ phép cộng làm rõ khác biệt

```python
# Python:
# 2 + "3" -> TypeError khi chạy.
```

```javascript
// JavaScript:
const value = 2 + "3"; // "23" do ép kiểu theo quy tắc +.
```

Hai ngôn ngữ đều có hành vi kiểu động trong nhiều thao tác, nhưng **quy tắc chuyển đổi** khác nhau. Nói “Python có kiểu động nhưng nghiêm về phép cộng số/chuỗi” có thông tin cụ thể hơn câu “Python mạnh hơn JavaScript”.

### 19.2. Có ép kiểu không, có an toàn không, có phát hiện sớm không là những câu hỏi khác nhau

Một ngôn ngữ có thể:

- Kiểm tra tĩnh nhưng cho cast cần kiểm tra runtime.
- Kiểm tra động nhưng từ chối nhiều phép trộn kiểu.
- Cho phép chuyển đổi ngầm với quy tắc chi tiết.
- Có công cụ phân tích tĩnh tùy chọn dù runtime là động.

**Phân loại đúng phải dựa trên quy tắc thực sự của ngôn ngữ và cấu hình công cụ.**

## 20. Lỗi kiểu và hiệu năng: đừng rút gọn quá mức

Người mới học đôi khi cho rằng “kiểu tĩnh thì luôn nhanh hơn kiểu động”. Kết luận này quá rộng.

Hiệu năng còn phụ thuộc:

- Trình biên dịch và khả năng tối ưu.
- Cấu trúc dữ liệu.
- Thuật toán và độ phức tạp.
- Cấp phát bộ nhớ và bộ gom rác.
- Chi phí boxing/unboxing hoặc chuyển đổi biểu diễn.
- Cách runtime tối ưu mã thường chạy (JIT).
- I/O, mạng, truy vấn DB và mức độ song song.

Kiểu tĩnh có thể cung cấp thông tin hữu ích cho tối ưu hóa, nhưng **không đủ** để bảo đảm mọi chương trình tĩnh chạy nhanh hơn mọi chương trình động.

### 20.1. Lỗi hiệu năng có thể xảy ra với chương trình đúng kiểu

```python
def co_trung_cham(a: list[int]) -> bool:
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            if a[i] == a[j]:
                return True
    return False
```

Hàm có thể đúng kiểu và đúng kết quả, nhưng trong trường hợp không có phần tử trùng, số lần so sánh tăng theo \(O(n^2)\).

Việc dùng kiểu `list[int]` không tự làm thuật toán thành \(O(n)\). Muốn cải thiện, có thể dùng cấu trúc tập hợp/bảng băm theo những giả định phù hợp.

### 20.2. Chi phí kiểm tra runtime có thể đáng giá

Thao tác xác thực JSON lúc nhận request tốn thời gian xử lý, nhưng nó có thể ngăn dữ liệu sai đi sâu vào chương trình, gây lỗi khó truy vết hoặc làm hỏng trạng thái.

Tối ưu hiệu năng không có nghĩa bỏ qua kiểm tra kiểu cần thiết. Nên **đo đúng tải**, xác định ranh giới kiểm tra hợp lý và tránh lặp kiểm tra một cách không cần thiết khi đã có bằng chứng đáng tin cậy.

## 21. Một quy trình đầy đủ từ mã nguồn tới dữ liệu sản xuất

Đối với một hệ thống quản lý thư viện, có thể kết hợp các cơ chế theo thứ tự sau:

1. **Thiết kế hợp đồng dữ liệu:** `bookId` là chuỗi, `quantity` là số nguyên 1–5, người dùng phải có quyền mượn.

2. **Kiểm tra mã trước khi chạy:** dùng checker tĩnh phù hợp với TypeScript, Java hoặc Python có annotation.

3. **Xây dựng và kiểm thử:** chạy các bài test đơn vị, tích hợp và tình huống biên, không chỉ dựa vào “build xanh”.

4. **Xác thực tại API:** sau khi parse JSON, kiểm tra trường và miền giá trị; không gán `unknown` thành object có kiểu chỉ bằng cast.

5. **Kiểm tra nghiệp vụ:** xác định mã sách còn tồn tại, tài khoản hợp lệ và lượng sách cho phép.

6. **Bảo vệ thao tác ghi:** giao dịch/ràng buộc cơ sở dữ liệu bảo đảm không có trạng thái cuối vi phạm bất biến.

7. **Giám sát vận hành:** log đủ thông tin không nhạy cảm, phân loại lỗi dữ liệu, lỗi mã và lỗi môi trường để cải tiến hệ thống.

### 21.1. Ví dụ phân chia trách nhiệm

| Thành phần | Câu hỏi nó có thể trả lời tốt |
| --- | --- |
| Compiler/type checker | “Mã đã biết này có dùng giá trị theo hợp đồng kiểu đã khai báo không?” |
| Runtime | “Đối tượng thực tế có hỗ trợ thao tác đang thực hiện không?” |
| Schema validator | “Payload hiện tại có hình dạng và miền giá trị đã cam kết không?” |
| Business rules | “Người dùng và đầu sách có thỏa điều kiện mượn không?” |
| Database constraints/transactions | “Trạng thái được ghi có giữ được toàn vẹn khi nhiều thao tác đồng thời không?” |
| Tests và verification | “Triển khai có trả đúng kết quả và bảo vệ bất biến trong những trường hợp được kiểm tra/chứng minh không?” |

Đặt trách nhiệm ở đúng tầng tránh hai cực đoan: **chỉ tin checker**, hoặc **bỏ hoàn toàn checker vì còn cần runtime validation**.

### 21.2. Phát hiện càng gần nguồn sai càng dễ giải thích

Nếu `quantity` là chuỗi, lỗi có thể được báo ngay tại API:

> “Trường quantity phải là số nguyên từ 1 đến 5.”

Điều đó thường dễ xử lý hơn để dữ liệu đi sâu vào công thức, phát sinh một lỗi cộng số/chuỗi ở nơi không biết request nào tạo ra nó.

Nhưng thông báo phải chính xác và bảo mật: không nên in toàn bộ token xác thực hoặc dữ liệu nhạy cảm vào log chỉ để giải thích lỗi kiểu.

## 22. Bảng quyết định: lỗi được phát hiện trước chạy hay khi chạy?

Hãy xem một số tình huống cụ thể, giả sử các checker được bật và mã nằm trong phạm vi kiểm tra.

| Tình huống | Kiểm tra tĩnh có thể phát hiện? | Kiểm tra khi chạy hoặc bước khác |
| --- | --- | --- |
| Gọi `double("3")` trong TypeScript, tham số cần `number`. | **Có**, thông thường phát hiện tại lời gọi. | Nếu vẫn phát hành mã JS, runtime có thể chạy theo quy tắc JS hoặc gây hậu quả sai. |
| Gọi `double("3")` trong Python không có annotation, hàm dùng `x * 2`. | Không có hợp đồng kiểu tĩnh để phân tích theo cách thường dùng. | Runtime trả `"33"`; cần test nghiệp vụ để biết sai. |
| Gọi `add_one("3")` trong Python, hàm dùng `x + 1`. | Checker có thể cảnh báo **nếu** có annotation/cách suy luận phù hợp. | `TypeError` khi phép cộng được thực thi. |
| Giá trị JSON `quantity` là chuỗi trong server TypeScript. | Checker chỉ biết kiểu của **biến tĩnh**; không tự biết bytes JSON ngoài. | Validator runtime có thể phát hiện ngay khi nhận. |
| TypeScript truy cập `title.toUpperCase()` với kiểu hợp chuỗi/`null` trong chế độ strict null. | **Có**, nếu chưa thu hẹp null. | Nếu vượt qua checker bằng cast/không kiểm tra, có thể lỗi lúc chạy. |
| Java ép `Object` thực sự chứa `Integer` thành `String`. | Cast có thể hợp lệ ở mức biên dịch. | `ClassCastException` khi thực hiện cast. |
| Công thức `quantity + price` thay vì nhân. | **Không thường xuyên**, vì kiểu có thể hoàn toàn hợp lệ. | Test/specification kiểm tra kết quả để phát hiện. |
| Hai yêu cầu tạo hai phiếu cho một bản sách. | Hệ thống kiểu cơ bản không đủ mô tả lịch đồng thời. | Ràng buộc DB, test cạnh tranh, kiểm chứng bất biến. |
| Mã sai cú pháp. | Parser phát hiện trước bước kiểm tra kiểu/việc chạy mã liên quan. | Không nhất thiết cần thực thi. |
| Tệp đầu vào không tồn tại. | Checker không biết chắc trạng thái filesystem thực tế. | Thao tác I/O thường báo lỗi khi chạy. |

Khi phân tích, hãy tránh câu “lỗi đó **chắc chắn** chỉ được phát hiện lúc chạy” nếu có thể thiết kế validator hoặc công cụ phân tích chuyên dụng để phát hiện sớm hơn. **Thời điểm phát hiện phụ thuộc cả công cụ, cấu hình và cách xây dựng quy trình**, không chỉ tên ngôn ngữ.

### 22.1. Một câu hỏi đôi: lỗi kiểu hay lỗi đặc tả?

Hãy xét:

```python
def double(x):
    return x * 2


assert double("3") == "33"
```

Theo ngữ nghĩa Python, đây là phép lặp chuỗi **hợp lệ**, không phải `TypeError`. Nhưng nếu đặc tả nói “nhận **số bản sách là số nguyên**, trả về số nguyên gấp đôi”, lời gọi với chuỗi phải bị **từ chối theo hợp đồng** hoặc được xử lý theo quy tắc chuyển đổi đã nêu.

Vì vậy:

\[
\text{Hành vi hợp lệ theo ngôn ngữ}
\ \not\Rightarrow\
\text{Hành vi đúng theo bài toán}.
\]

### 22.2. Một câu hỏi ba: dữ liệu sai từ đâu và ai phát hiện?

Giả sử client TypeScript khai báo `quantity: number`, nhưng một người dùng gửi request HTTP trực tiếp với `"quantity": "3"`. Ta cần phân biệt:

1. Kiểu TypeScript bảo vệ **các lời gọi trong mã TypeScript được phân tích**.
2. HTTP không truyền một chứng chỉ rằng payload đã qua checker.
3. Server cần xác thực **giá trị thực tế**, bất kể client viết bằng ngôn ngữ gì.

Đây là nền tảng của nguyên tắc **không tin dữ liệu ngoài chỉ vì tên kiểu hoặc chữ ký hàm ở phía gửi**.

## 23. Chọn chiến lược kiểm tra kiểu theo nhu cầu dự án

Không có quy tắc “mọi dự án phải dùng một cách giống nhau”. Có thể đánh giá các yếu tố:

### 23.1. Quy mô và độ thay đổi của mã

Trong hệ thống có hàng nghìn lời gọi hàm, kiểu tĩnh hỗ trợ phát hiện những chỗ dùng chữ ký cũ sau khi thay đổi API. Công cụ IDE có thể cung cấp gợi ý và điều hướng dựa trên cấu trúc kiểu.

Trong một script nhỏ thăm dò dữ liệu, kiểu động có thể giúp thử nhanh các cấu trúc chưa ổn định. Nhưng nếu script chuyển thành dịch vụ chạy lâu dài, việc bổ sung annotation, kiểm tra đầu vào và test hồi quy thường đem lại giá trị.

### 23.2. Dữ liệu có cấu trúc cố định hay biến đổi?

Một API công khai có schema rõ thường hưởng lợi từ kiểu và bộ sinh client dựa trên schema. Một công cụ xử lý nhiều loại JSON có thể cần biểu diễn `unknown` hoặc một cây dữ liệu động, rồi dần xác thực các nút trước khi dùng.

Tính linh hoạt của dữ liệu không buộc phải bỏ kiểm tra: ta có thể **giữ kiểu chưa xác định ở ranh giới**, kiểm tra rồi chuyển sang kiểu cụ thể trong phần lõi.

### 23.3. Lỗi gây hậu quả lớn hay nhỏ?

Một chương trình minh họa chỉ in số ra terminal có chi phí lỗi khác với hệ thống thanh toán hoặc quản lý tồn kho. Với tác vụ có hậu quả lớn, nên cân nhắc:

- Hệ thống kiểu diễn đạt nhiều bất biến hơn, khi phù hợp.
- Kiểm tra schema và miền giá trị ở ranh giới.
- Test theo thuộc tính và ca biên.
- Ràng buộc dữ liệu và giao dịch.
- Giám sát/phục hồi khi môi trường ngoài thất bại.

Không nên xem kiểm tra kiểu là biện pháp duy nhất trong các hệ thống cần tin cậy.

### 23.4. Đường phát triển tăng dần cho Python

Một dự án Python hiện có có thể:

1. Ghi kiểu cho những **giao diện công khai** quan trọng.
2. Thêm checker tĩnh trong quy trình CI và cấu hình mức nghiêm ngặt phù hợp.
3. Giảm `Any` không cần thiết ở luồng xử lý nghiệp vụ.
4. Xác thực dữ liệu khi nhận JSON, tệp hoặc kết quả dịch vụ ngoài.
5. Tách hàm tính toán thuần khỏi I/O và tác dụng phụ để dễ kiểm thử.
6. Bổ sung test cho những lỗi đã từng xảy ra.

Đây không phải việc “biến Python thành Java”; nó tận dụng **khả năng kiểm tra tĩnh tùy chọn** và giữ hành vi runtime Python.

### 23.5. Quy trình cần chặn những lỗi đã xác nhận

Nếu tổ chức chọn checker tĩnh để ngăn lỗi trước khi phát hành, cần bảo đảm:

- Checker thực sự **được chạy** trên phần mã liên quan.
- Cấu hình không vô tình bỏ qua mọi lỗi quan trọng.
- Build/CI được thiết kế để **không phát hành** khi có lỗi loại đã chọn.
- Những ngoại lệ như `Any`, cast hoặc bỏ qua cảnh báo có lý do và được rà soát.

Không thể tuyên bố hệ thống đã được type-check chỉ vì dự án có tệp cấu hình checker mà chưa từng thực thi nó.

## 24. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Kiểu tĩnh nghĩa là chương trình được biên dịch, kiểu động nghĩa là được thông dịch.” | Hai trục khác nhau; Python có bytecode, JVM có JIT. | Phân biệt checker với cơ chế thực thi. |
| “Kiểu động là không có kiểu.” | Các đối tượng Python có kiểu và phép toán được kiểm tra khi chạy. | Kiểu động là cách kiểm tra theo giá trị thực tế. |
| “Kiểu tĩnh thì không bao giờ có lỗi runtime.” | Null, cast, I/O, chỉ số, dữ liệu ngoài và lỗi logic vẫn tồn tại. | Nêu bảo đảm cụ thể của checker. |
| “Checker pass nghĩa là chương trình đúng.” | Công thức toán học và bất biến có thể sai dù kiểu hợp lệ. | Kết hợp test, đặc tả và ràng buộc. |
| “Viết `quantity: int` trong Python tự chặn mọi chuỗi.” | Annotation không tự tạo kiểm tra tham số runtime. | Dùng checker và validation khi cần. |
| “Suy luận kiểu nghĩa là kiểu động.” | Java `var` và TypeScript suy luận kiểu nhưng vẫn kiểm tra tĩnh. | Tách cú pháp khai báo khỏi thời điểm kiểm tra. |
| “TypeScript đảm bảo JSON từ mạng có đúng schema.” | Kiểu TypeScript không tự chạy như validator JSON. | Dùng `unknown` và xác thực runtime. |
| “`as Book` có nghĩa đã kiểm tra object.” | Cast/assertion TypeScript không tự xác thực cấu trúc lúc chạy. | Kiểm tra các trường trước khi dùng. |
| “`Any` vẫn có bảo đảm như kiểu cụ thể.” | `Any` cho phép nhiều thao tác không được kiểm chứng. | Giới hạn `Any` và dùng `unknown` khi dữ liệu chưa tin cậy. |
| “Một số có kiểu `number` thì là số nguyên không âm.” | Có số thực, số âm và các giá trị không hữu hạn. | Kiểm tra miền giá trị. |
| “`None` hoặc `null` bằng 0.” | Thiếu giá trị và giá trị 0 có nghĩa khác nhau. | Biểu diễn và kiểm tra riêng. |
| “Kiểu tĩnh luôn làm chương trình nhanh hơn.” | Hiệu năng chịu ảnh hưởng nhiều tầng, nhất là I/O và thuật toán. | Đo với workload thật. |
| “Không có annotation thì không có cách kiểm tra dữ liệu.” | Runtime có `isinstance`, schema validator và các kiểm tra nghiệp vụ. | Chọn kiểm tra tại ranh giới thích hợp. |
| “Có annotation thì không cần test.” | Checker không biết mọi đặc tả và dữ liệu môi trường. | Dùng test cho hành vi và các trường hợp biên. |
| “Ngôn ngữ kiểu tĩnh không bao giờ dùng kiểm tra động.” | Java vẫn kiểm tra downcast và nhiều điều kiện runtime. | Xem từng thao tác, không gán nhãn tuyệt đối. |
| “Kiểu mạnh/yếu có một định nghĩa duy nhất.” | Thuật ngữ được dùng theo nhiều tiêu chí khác nhau. | Nói rõ việc ép kiểu, kiểm tra, chuyển đổi hay an toàn bộ nhớ. |
| “Phát hiện lỗi muộn là lỗi của riêng kiểu động.” | Dữ liệu ngoài, điều kiện môi trường và race cũng có thể lỗi muộn trong ngôn ngữ kiểu tĩnh. | Xác định tầng chịu trách nhiệm phát hiện. |
| “Ép chuỗi `"3"` thành số luôn tốt.” | Có thể che giấu client sai hợp đồng hoặc gây khác biệt ngữ nghĩa. | Quy định rõ cho phép chuẩn hóa hay yêu cầu đúng kiểu gốc. |

## 25. Bài tập vận dụng có hướng giải

### Bài 1 — Phân biệt hai loại kiểm tra

Cho hai hàm:

```typescript
function square(x: number): number {
  return x * x;
}

// square("4");
```

```python
def square(x):
    return x * x

# Lời gọi sau gây TypeError khi chạy vì cả hai toán hạng là str:
# square("4")
```

Hãy chỉ ra trường hợp nào được phát hiện như lỗi kiểu và khi nào.

**Hướng giải:** lời gọi TypeScript `square("4")` với checker đang hoạt động không phù hợp tham số `number`, nên có thể bị báo **trước chạy**. Trong Python, `"4" * "4"` là phép nhân giữa hai chuỗi và phát sinh `TypeError` nếu gọi hàm với chuỗi `"4"`. Đây là phép toán khác với ví dụ `"4" * 2`, vốn trả `"44"`. Muốn kiểm tra lỗi Python bằng test, phải xác nhận ngoại lệ được ném ra thay vì viết một phép `assert` mong nhận giá trị trả về.

**Thử sửa test Python:**

```python
def square(x):
    return x * x

try:
    square("4")
except TypeError:
    pass
else:
    raise AssertionError("Phải phát sinh TypeError")
```

Bài tập minh họa vì sao phải đọc **kiểu của cả hai toán hạng** và không đoán từ tên `square`.

### Bài 2 — Runtime hợp lệ nhưng sai nghiệp vụ

Xét:

```python
def double(x):
    return x * 2

result = double("3")
```

**Câu hỏi:** `result` bằng gì? Có `TypeError` không? Nếu nghiệp vụ cần `int` thì lỗi nằm ở đâu?

**Đáp án:** `result == "33"` và không có `TypeError`. Theo Python, lặp chuỗi hai lần là hợp lệ. Nhưng hợp đồng “số bản sách phải là số nguyên, trả gấp đôi” bị vi phạm. Có thể thêm kiểm tra kiểu/miền ngay đầu hàm hoặc trước khi gọi.

### Bài 3 — Chú thích kiểu Python có kiểm tra lúc chạy không?

```python
def return_as_int(x: int) -> int:
    return x

result = return_as_int("A")
```

**Đáp án:** lời gọi Python thông thường vẫn có thể trả `"A"` dù annotation ghi `int`. Một checker tĩnh có thể cảnh báo tại lời gọi; nhưng annotation không tự phát sinh `TypeError` khi runtime chỉ trả lại đối tượng.

### Bài 4 — Suy luận kiểu Java

```java
var quantity = 3;
// quantity = "3";
```

**Câu hỏi:** vì sao có `var` nhưng biến không trở thành kiểu động?

**Đáp án:** trình biên dịch suy luận `quantity` có kiểu `int`. Phép gán tiếp theo một chuỗi `String` không phù hợp `int` và bị từ chối khi biên dịch. **Không viết tường minh tên kiểu** khác với **thay đổi kiểu tùy ý lúc chạy**.

### Bài 5 — JSON sai kiểu trong ứng dụng TypeScript

Một server TypeScript có:

```typescript
type Request = { quantity: number };
```

Nhưng HTTP client gửi:

```json
{"quantity": "3"}
```

**Đáp án:** kiểu `Request` chỉ mô tả một hợp đồng ở mức mã TypeScript; nó không tự xác thực JSON từ bên ngoài. Server nên parse dữ liệu thành giá trị chưa tin cậy, kiểm tra `quantity` là số nguyên hợp lệ, rồi mới dùng như `Request`. Nếu chỉ ép kiểu, kết quả runtime vẫn có thể là chuỗi.

### Bài 6 — Union và thu hẹp

Cho:

```typescript
function title(x: string | null): string {
  // return x.toUpperCase();
  return x === null ? "Không có" : x.toUpperCase();
}
```

**Câu hỏi:** vì sao câu lệnh return đã chú thích có thể bị checker từ chối khi bật strict null?

**Đáp án:** `x` có thể là `null`, không hỗ trợ `toUpperCase`. Nhánh `x === null` cho checker bằng chứng để chỉ gọi phương thức chuỗi khi `x` là `string`.

### Bài 7 — `unknown` hay `any`?

Một hàm nhận giá trị từ JSON chưa kiểm chứng. Nên khai báo `unknown` hay `any` trong TypeScript nếu muốn bắt buộc người xử lý kiểm tra trước khi sử dụng?

**Đáp án:** `unknown` thích hợp hơn. Nó cho phép biểu diễn “chưa biết kiểu” nhưng yêu cầu kiểm tra/thu hẹp trước các phép toán cụ thể. `any` có thể bỏ qua nhiều bảo đảm kiểu, dễ để dữ liệu sai đi sâu vào chương trình.

### Bài 8 — Java cast khi chạy

```java
Object value = Integer.valueOf(7);
// String s = (String) value;
```

**Câu hỏi:** tại sao câu cast có thể vượt qua kiểm tra tĩnh nhưng lại lỗi khi chạy?

**Đáp án:** kiểu khai báo `Object` chưa xác định lớp thực tế của object, còn phép cast về `String` được cú pháp/luật kiểu cho phép kiểm tra runtime. Đối tượng thực tế là `Integer` nên cast thất bại và phát sinh `ClassCastException`.

### Bài 9 — Kiểu đúng nhưng công thức sai

```typescript
function total(qty: number, price: number): number {
  return qty + price;
}
```

Nếu đặc tả là “thành tiền = số lượng × đơn giá”, checker có phát hiện lỗi không?

**Đáp án:** trong hệ thống kiểu cơ bản, thường không: phép cộng hai `number` trả `number`, đúng hợp đồng kiểu. Cần test đầu vào, ví dụ `qty=3`, `price=120000`, kỳ vọng `360000` nhưng hàm trả `120003`.

### Bài 10 — `0` khác với chưa có giá trị

Ứng dụng cần lưu số bản sách còn lại. Hãy chọn kiểu kết quả cho hàm tìm số lượng có thể **chưa kiểm kê**.

**Hướng giải:** dùng kiểu thể hiện cả số nguyên và trạng thái chưa biết, ví dụ Python `int | None` hoặc TypeScript `number | null`; kiểm tra riêng `0`. Tránh dùng `value or default` trong Python, vì `0` sẽ bị thay bằng mặc định.

### Bài 11 — Không có lỗi kiểu nhưng có race condition

Hai yêu cầu mượn cùng đầu sách đều gửi `quantity=1` đúng kiểu. Kho chỉ còn một bản. Vì sao có thể vẫn tạo hai phiếu?

**Hướng giải:** lỗi nằm ở **thứ tự kiểm tra và cập nhật trạng thái dùng chung**, không ở kiểu số lượng. Cần cơ chế cập nhật/ghi giao dịch bảo vệ bất biến, đồng thời kiểm thử tình huống cạnh tranh.

### Bài 12 — Phát hiện lỗi ở giai đoạn nào?

Phân loại các ví dụ:

1. Thiếu dấu `:` trong câu lệnh `if` của Python.
2. Gọi hàm Java với kiểu tham số không phù hợp tại nơi trình biên dịch thấy rõ.
3. Python gọi `len(3)`.
4. Chương trình đã qua checker nhưng trả phí mượn sai.
5. Server gặp lỗi kết nối DB.

**Đáp án định hướng:** (1) parser/cú pháp; (2) kiểm tra tĩnh/biên dịch; (3) `TypeError` khi lời gọi chạy; (4) kiểm thử logic, đặc tả hoặc kiểm chứng; (5) I/O/runtime. Một hệ thống có thêm phân tích chuyên dụng có thể phát hiện vài tình huống sớm hơn, nhưng không nên gộp mọi loại lỗi thành “lỗi kiểu”.

### Bài 13 — Generic giữ quan hệ kiểu

Xét:

```typescript
function first<T>(items: T[]): T | undefined {
  return items[0];
}
```

**Câu hỏi:** generic giúp gì so với một hàm luôn trả `any`?

**Đáp án:** checker có thể theo dõi phần tử trả về có liên quan tới kiểu của mảng đầu vào; đồng thời `undefined` diễn đạt trường hợp mảng rỗng. `any` làm mất nhiều thông tin và dễ che giấu những thao tác không phù hợp.

### Bài 14 — Validator Python và Boolean

Tại sao đoạn sau chưa đủ nghiêm ngặt cho dữ liệu `quantity`?

```python
def valid(quantity):
    return isinstance(quantity, int) and quantity >= 0

assert valid(True) is True
```

**Đáp án:** `bool` là lớp con của `int` trong Python, nên `True` được nhận như số 1. Nếu hợp đồng JSON yêu cầu số lượng phải là số nguyên chứ không phải Boolean, có thể dùng `type(quantity) is int` và kiểm tra khoảng phù hợp.

### Bài 15 — Kiểm tra kiểu có thể từ chối mã thực tế chạy được

Một checker TypeScript nhìn thấy biến `x: string | number`. Trong thực tế, các test hiện tại chỉ gửi số. Vì sao checker có thể từ chối `x.toFixed(2)`?

**Đáp án:** chữ ký cho phép cả chuỗi, không chỉ các giá trị mà test đã tình cờ sử dụng. Checker cần bằng chứng rằng `x` là số tại vị trí gọi. Viết nhánh `typeof x === "number"` hoặc sửa hợp đồng nếu thực sự chỉ chấp nhận số.

### Bài 16 — Từ kiểu tới bất biến cơ sở dữ liệu

Một bảng lưu `quantity INTEGER NOT NULL` nhưng nghiệp vụ yêu cầu 1–5. Ràng buộc nào còn thiếu?

**Hướng giải:** thêm ràng buộc kiểu miền giá trị, ví dụ `CHECK (quantity BETWEEN 1 AND 5)` trong hệ quản trị hỗ trợ; kiểm tra ở API để báo lỗi dễ hiểu; quản lý bất biến liên bảng và đồng thời bằng giao dịch/ràng buộc phù hợp.

### Bài 17 — Cấp kiểm tra cho một request mượn sách

Hãy sắp các bước: kiểm tra quyền, parse JSON, kiểm tra kiểu `quantity`, tạo phiếu mượn, kiểm tra tồn kho có thẩm quyền, xác thực hợp đồng số lượng.

**Hướng giải:** parse JSON → kiểm tra hình dạng/kiểu → kiểm tra miền giá trị → kiểm tra quyền và tồn kho từ nguồn có thẩm quyền → thực hiện ghi có phối hợp giao dịch → trả kết quả. Khi nhiều request chạy đồng thời, một lần đọc tồn kho sớm không đủ: bước ghi vẫn phải giữ bất biến.

### Bài 18 — Giới hạn của thuật ngữ “kiểu mạnh”

Bạn thấy nhận định: “Python kiểu mạnh nên không bao giờ có lỗi kiểu, còn Java kiểu tĩnh nên không bao giờ lỗi runtime.” Hãy chỉ ra ít nhất hai sai sót.

**Đáp án:** Python có thể ném `TypeError` lúc chạy, ví dụ `3 + "4"`. Java có thể ném `ClassCastException`, `NullPointerException` hoặc lỗi I/O lúc chạy. “Kiểu mạnh” là thuật ngữ có nhiều cách dùng; nên mô tả **cơ chế chuyển đổi/kiểm tra** cụ thể và **lớp lỗi được ngăn**.

## 26. Bảng kiểm khi chọn hoặc đánh giá một hệ thống kiểm tra kiểu

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Hợp đồng kiểu của hàm có rõ không? | Biết kiểu tham số, giá trị trả về và trường hợp không có kết quả. |
| Có phân biệt kiểu tĩnh và động không? | Nêu đúng lúc checker phân tích và lúc runtime kiểm tra. |
| Có nhầm kiểu với cơ chế chạy không? | Không suy từ “bytecode”, “JIT” hay “biên dịch” ra loại kiểm tra kiểu. |
| Kiểu được suy luận hay viết rõ? | Hiểu suy luận vẫn có thể là kiểu tĩnh. |
| Checker có thực sự chạy không? | Có công cụ, phạm vi, cấu hình và chính sách chặn lỗi. |
| Có `Any`, cast hoặc vùng bỏ qua cảnh báo không? | Có lý do sử dụng và kiểm soát mức bảo đảm. |
| Giá trị thiếu có được biểu diễn không? | Phân biệt null/None với 0 hoặc chuỗi rỗng. |
| Union có được thu hẹp trước khi dùng không? | Có kiểm tra nhánh và tránh thao tác không được mọi kiểu hỗ trợ. |
| Có generic nào cần giữ quan hệ kiểu? | Không làm mất thông tin bằng `Any` không cần thiết. |
| Dữ liệu ngoài có được kiểm tra ở runtime không? | Parse, xác thực trường, kiểu và miền trước khi xử lý. |
| Có dựa vào ép kiểu ngầm không? | Quy định chính sách chuyển đổi rõ, tránh nhận dữ liệu sai ngoài ý muốn. |
| Có quy tắc nghiệp vụ không thể diễn tả bằng kiểu đơn giản? | Có validation, test và bất biến phù hợp. |
| Có đồng thời và giao dịch không? | Có kiểm soát tranh chấp tại nguồn trạng thái có thẩm quyền. |
| Có kiểm thử hành vi không? | Kiểm tra cả kết quả đúng, dữ liệu biên và lỗi môi trường. |
| Có phân loại lỗi trong log không? | Phân biệt cú pháp, kiểu, validation, quyền, nghiệp vụ, I/O. |
| Có bảo vệ dữ liệu nhạy cảm không? | Không ghi token và payload riêng tư không cần thiết vào thông báo lỗi. |
| Có đo hiệu năng thực tế không? | Không kết luận “kiểu tĩnh nhanh hơn” chỉ từ nhãn ngôn ngữ. |

## 27. Tổng kết

**Kiểm tra kiểu tĩnh** phân tích chương trình trước khi chạy những đường đi đang được xem xét, sử dụng khai báo, suy luận và quy tắc kiểu để loại bỏ nhiều phép dùng giá trị không phù hợp. **Kiểm tra kiểu động** xem xét đối tượng và thao tác thực tế trong quá trình thực thi, cho phép hành vi linh hoạt nhưng có thể chỉ bộc lộ lỗi khi một đường đi cụ thể xảy ra.

Các kết luận then chốt:

- **Tĩnh/động khác biên dịch/thông dịch.** Java, TypeScript, Python và JavaScript có thể dùng những bước thực thi khác nhau; cách kiểm tra kiểu không được quyết định chỉ bằng việc có bytecode hoặc JIT.
- **Suy luận kiểu khác kiểu động.** Java `var` hoặc TypeScript suy luận kiểu vẫn có quy tắc kiểm tra tĩnh.
- **Annotation Python không tự xác thực runtime.** Muốn phát hiện lỗi trước chạy cần công cụ checker; muốn bảo vệ dữ liệu ngoài cần validator chạy thực sự.
- **TypeScript không tự kiểm tra JSON.** Kiểu `LoanRequest` và phép `as` không thay cho việc xác thực cấu trúc, kiểu trường và giá trị khi nhận payload.
- **Ngôn ngữ kiểu tĩnh vẫn có kiểm tra khi chạy.** Java có thể gặp lỗi cast, null, chỉ số và I/O; TypeScript sau khi chuyển sang JavaScript vẫn chịu ngữ nghĩa runtime của JavaScript.
- **Không phải mọi lỗi đều là lỗi kiểu.** Một công thức sai, tồn kho âm hoặc hai request cùng mượn bản cuối có thể xảy ra với dữ liệu hoàn toàn đúng kiểu.
- **Hiệu quả cao nhất đến từ nhiều tầng bảo vệ.** Kiểm tra tĩnh, validation động, kiểm thử, ràng buộc cơ sở dữ liệu và cơ chế đồng thời bổ sung nhau.

Khi gặp một lỗi trong chương trình, hãy hỏi: **“Đây là lỗi cú pháp, sai kiểu, sai giá trị hay sai nghiệp vụ? Công cụ nào có đủ thông tin để phát hiện? Nó có thể phát hiện trước khi chạy không, hay cần nhìn giá trị và trạng thái thực tế? Và làm thế nào để chặn lỗi ở ranh giới sớm nhất có thể mà vẫn giữ đúng hợp đồng?”**. Trả lời những câu hỏi ấy giúp chọn hệ thống kiểm tra phù hợp và thiết kế phần mềm có thể tin cậy hơn, thay vì dựa vào nhãn “kiểu tĩnh” hoặc “kiểu động” một cách đơn giản.
