# Trạng thái ký hiệu và điều kiện đường đi

**Thực thi ký hiệu** (*symbolic execution*) là một kỹ thuật phân tích chương trình bằng cách cho biến đầu vào mang **biểu thức ký hiệu**, thay vì luôn gán một giá trị cụ thể. Khi gặp phép gán, chương trình cập nhật các biểu thức đó; khi gặp nhánh, bộ phân tích tích lũy **điều kiện đường đi** (*path condition*, thường viết `PC`). Mỗi đường đi cho ta một tập ràng buộc mô tả **những đầu vào khiến chương trình đi theo đường đó**.

Trong phân tích tĩnh mã nguồn và bytecode Java, hai khái niệm **trạng thái ký hiệu** (*symbolic state*) và **điều kiện đường đi** là nền tảng để hiểu vì sao công cụ có thể tìm được một đường gây `NullPointerException`, phát hiện nhánh không thể thực thi, sinh đầu vào kiểm thử hoặc giải thích cảnh báo. Chúng cũng giúp người học hiểu tại sao phân tích có thể chậm, bỏ sót đường đi hoặc báo false positive khi mô hình thư viện hay ngữ nghĩa Java chưa đầy đủ.

Sau bài học, bạn có thể:

1. Phân biệt **giá trị cụ thể**, **biểu thức ký hiệu**, **môi trường ký hiệu** và **điều kiện đường đi**.
2. Mô tả cách thực thi ký hiệu cập nhật trạng thái qua phép gán, biểu thức và nhánh `if/else`.
3. Tính tay các nhánh trên một phương thức Java và tìm ràng buộc khả thi hoặc mâu thuẫn.
4. Hiểu vai trò của **solver SAT/SMT**, kết quả `SAT`, `UNSAT` và `UNKNOWN`.
5. Nhận diện tác động của tràn số, ngoại lệ, tham chiếu, heap, vòng lặp và lời gọi hàm lên độ đúng/độ chính xác.
6. Đọc đường thực thi trong cảnh báo và chọn cách áp dụng thực tế trong IDE, build và CI.

## 1. Giá trị cụ thể khác biểu thức ký hiệu như thế nào?

Khi chạy Java thông thường với `x = 3`, phép toán `x + 2` trả giá trị cụ thể `5`. Trong thực thi ký hiệu, ta đặt đầu vào `x = X`, với `X` là **ký hiệu đại diện cho một giá trị đầu vào chưa xác định**. Phép toán tạo biểu thức `X + 2`, chưa cần chọn `X` cụ thể.

| Phép toán | Thực thi cụ thể | Thực thi ký hiệu |
| --- | --- | --- |
| Đọc tham số `x` | `3` | `X` |
| Tính `x + 2` | `5` | `X + 2` |
| Kiểm tra `x > 0` | `true` | Điều kiện `X > 0` |
| Gán `y = x * 2` | `y = 6` | `y = 2 * X` |
| Truy cập `y` ở dòng sau | `6` | Biểu thức `2 * X` |

Một ký hiệu như `X` không nhất thiết biểu diễn số nguyên toán học vô hạn: nếu `x` có kiểu Java `int`, một bộ thực thi ký hiệu chính xác phải xét biểu thức trên **bitvector 32 bit có dấu** hoặc mô hình tương đương của `int`. Việc này đặc biệt quan trọng khi kiểm tra tràn số, phép dịch bit và ép kiểu.

**Không đồng nhất ba khái niệm:**

- **Biểu thức ký hiệu** (*symbolic expression*): công thức biểu diễn giá trị, ví dụ `X + 2`.
- **Trạng thái ký hiệu** (*symbolic state*): toàn bộ thông tin mà engine lưu để tiếp tục mô phỏng chương trình, không chỉ một biểu thức.
- **Điều kiện đường đi** (*path condition*): công thức ràng buộc những giá trị đầu vào khiến luồng điều khiển đã đi qua các nhánh đang xét.

## 2. Trạng thái ký hiệu gồm những thành phần nào?

Một mô hình minh họa có thể viết:

\[
\mathcal{S} = \langle pc,\ \sigma,\ H,\ \Phi,\ K \rangle
\]

Trong đó:

| Thành phần | Nội dung | Ví dụ |
| --- | --- | --- |
| `pc` – program counter | Vị trí câu lệnh hoặc khối đang phân tích | Đang đứng trước `if (x > 0)` |
| `σ` – symbolic environment/store | Ánh xạ biến cục bộ/tham số sang biểu thức ký hiệu | `x ↦ X, y ↦ X + 2` |
| `H` – heap/memory | Trạng thái trừu tượng của đối tượng, mảng, trường hoặc tham chiếu | `H[r].balance ↦ B` |
| `Φ` – path condition | Các ràng buộc của đường đi hiện tại | `X > 0 ∧ X < 10` |
| `K` – continuation/control state | Ngữ cảnh tiếp tục thực thi: stack lời gọi, handler ngoại lệ, v.v. | Quay về caller sau lời gọi |

Đây là **một mô hình diễn giải**, không phải định dạng dữ liệu bắt buộc của mọi bộ thực thi ký hiệu. Có công cụ đưa heap vào môi trường, lưu `Φ` như biểu thức SMT, dùng biểu diễn SSA hoặc chỉ phân tích trong một phương thức. Nếu đang học ví dụ chỉ có `int` và không có đối tượng, ta thường lược bỏ `H` và `K` để tập trung vào `(pc, σ, Φ)`.

### Bất biến cần giữ ở mỗi trạng thái

Với một engine hướng tới tính đúng đắn bảo thủ, mỗi trạng thái ký hiệu phải mô tả được các lần chạy cụ thể tương ứng. Nếu một đường thật bị bỏ qua do mô hình hóa thiếu hoặc do đặt điều kiện sai, cảnh báo có thể trở thành **false negative**. Nếu trạng thái bao phủ cả những khả năng không thực tế, công cụ có thể tạo **false positive**.

Trạng thái ký hiệu thường lưu riêng hai phần:

```text
Môi trường ký hiệu σ:
    x -> X
    y -> X + 2

Điều kiện đường đi Φ:
    X > 0 AND X < 10
```

Hai phần có vai trò khác nhau. `σ(y) = X + 2` cho biết cách **tính** `y` từ đầu vào; `Φ` cho biết những đầu vào nào **có thể đi tới** vị trí hiện tại.

## 3. Cách cập nhật trạng thái qua từng câu lệnh

Mỗi loại câu lệnh tạo ra một **bước chuyển trạng thái ký hiệu** (*symbolic transition*). Chúng ta xét trước biến cục bộ đơn giản.

### 3.1. Phép gán

```java
static int twicePlusOne(int x) {
    int y = x * 2;
    y = y + 1;
    return y;
}
```

Giả sử đầu vào `x` được gán ký hiệu `X`, điều kiện ban đầu `Φ = true`.

| Bước | Môi trường `σ` | Điều kiện `Φ` |
| --- | --- | --- |
| Vào phương thức | `x ↦ X` | `true` |
| `y = x * 2` | `x ↦ X, y ↦ 2X` | `true` |
| `y = y + 1` | `x ↦ X, y ↦ 2X + 1` | `true` |
| `return y` | Giá trị trả về: `2X + 1` | `true` |

Không có nhánh nên điều kiện đường đi không đổi. Với kiểu `int`, phép nhân và cộng phải tuân theo ngữ nghĩa tràn số 32 bit; `2X + 1` là cách viết toán học giản lược của biểu thức bitvector.

Khi có phép gán lại, cần **dùng giá trị cũ của vế phải rồi mới cập nhật biến đích**:

```java
int a = input;  // σ(a) = A
a = a + 3;     // σ(a) mới = A + 3
a = a * 2;     // σ(a) mới = 2 * (A + 3)
```

Trong SSA/IR, những giá trị kế tiếp có thể đặt tên `a0`, `a1`, `a2`. Nhưng SSA là **hình thức biểu diễn**, còn thực thi ký hiệu là **quá trình đánh giá biểu thức và ràng buộc** trên những giá trị đó.

### 3.2. Điều kiện và tách đường đi

Nếu gặp:

```java
if (x > 0) {
    positive();
} else {
    nonPositive();
}
```

và `σ(x) = X`, engine có thể tạo hai trạng thái:

```text
Nhánh true:
    Φ_true = Φ_parent AND (X > 0)

Nhánh false:
    Φ_false = Φ_parent AND (X <= 0)
```

Điều kiện ở nhánh false là **phủ định** của điều kiện gốc trong ngữ nghĩa đang xét. Với những kiểu như `double`, phủ định của `x > 0.0` không thể diễn giải đơn giản như “chỉ có `x <= 0.0`” nếu bỏ qua `NaN`: `NaN` cũng làm biểu thức `x > 0.0` sai.

### 3.3. Điều kiện đã biết có thể khiến nhánh mới bất khả thi

Giả sử `Φ` đã chứa `X > 0` và câu lệnh tiếp theo kiểm tra `X <= 0`. Trên nhánh true, công cụ nhận:

\[
\Phi' = (X > 0) \land (X \leq 0).
\]

Điều kiện này **không thỏa được** (*unsatisfiable*, `UNSAT`) đối với cùng một giá trị số nguyên `X`. Engine có thể loại nhánh khỏi việc khám phá tiếp.

**Khác biệt cốt lõi với quét cú pháp:** công cụ không chỉ thấy có một câu `if` khác; nó dùng **những ràng buộc đã tích lũy** để chứng minh nhánh không thể tới.

## 4. Ví dụ xuyên suốt: lập bảng đường đi của một phương thức Java

Ta dùng `long` cho hiệu giữa hai tham số `int` để tránh tràn số khi trừ:

```java
static int compareAndLabel(int x, int y) {
    long difference = (long) y - x;

    if (x < 0) {
        return -1;
    }

    if (difference > 0) {
        return 1;
    }

    return 0;
}
```

Giả sử đầu vào ký hiệu là `X` và `Y`, đều thuộc miền giá trị `int`. Vì hai giá trị `int` nằm trong `[-2^31, 2^31 - 1]`, hiệu `(long)Y - X` luôn nằm trong phạm vi `long`; phép trừ ở đây **không tràn**.

Ban đầu:

```text
σ(x) = X
σ(y) = Y
Φ = true
```

Sau phép gán `difference`:

```text
σ(difference) = (long)Y - X
Φ vẫn là true
```

### 4.1. Đồ thị các nhánh

```mermaid
flowchart TD
    A["Entry: difference = (long)y - x"] --> B{"x < 0 ?"}
    B -->|true| C["P1: return -1"]
    B -->|false| D{"difference > 0 ?"}
    D -->|true| E["P2: return 1"]
    D -->|false| F["P3: return 0"]
```

### 4.2. Bảng trạng thái và điều kiện đường đi

| Đường | Các quyết định trên đường | Điều kiện đường đi `Φ` | Giá trị trả về | Đầu vào ví dụ |
| --- | --- | --- | --- | --- |
| `P1` | `x < 0` đúng | `X < 0` | `-1` | `x=-2, y=9` |
| `P2` | `x < 0` sai, `difference > 0` đúng | `X ≥ 0 ∧ Y-X > 0` | `1` | `x=2, y=5` |
| `P3` | Hai điều kiện đều sai | `X ≥ 0 ∧ Y-X ≤ 0` | `0` | `x=3, y=1` |

Đây là các điều kiện cần và đủ để đi theo từng đường trong **mô hình minh họa không có hiệu ứng phụ hay ngoại lệ khác**. Chúng cũng cho thấy vì sao một trạng thái ký hiệu phải giữ **cả môi trường** và **điều kiện**: `difference` chỉ được lưu dưới dạng `Y-X`, nhưng ý nghĩa của biểu thức tại nhánh thứ hai còn phụ thuộc `X ≥ 0` từ nhánh trước.

### 4.3. Một đường mâu thuẫn

Giờ thêm một điều kiện lồng nhau:

```java
static boolean impossible(int x) {
    if (x > 0) {
        if (x <= 0) {
            return true; // Nhánh không thể tới.
        }
    }
    return false;
}
```

Để tới `return true`, cần đồng thời `X > 0` và `X <= 0`. Solver có thể trả `UNSAT`, cho biết đường đó không có đầu vào thỏa mãn. Điều kiện mâu thuẫn khác với nhánh hiếm gặp: nhánh hiếm vẫn có nhân chứng cụ thể, còn nhánh bất khả thi thì không có trong mô hình.

## 5. Path condition và solver SAT/SMT

**Bộ giải ràng buộc** (*solver*) kiểm tra một công thức có đầu vào thỏa mãn hay không. Thực thi ký hiệu thường sử dụng **SMT solver** (*Satisfiability Modulo Theories*), vì điều kiện đường đi có thể liên quan số nguyên, bitvector, mảng, tham chiếu hoặc các lý thuyết khác, không chỉ biến Boolean đơn giản.

| Kết quả solver | Ý nghĩa | Hành động hợp lý |
| --- | --- | --- |
| `SAT` | Tìm thấy phép gán cho ký hiệu thỏa công thức trong mô hình | Có thể lấy **model/counterexample** làm đầu vào kiểm thử nếu mô hình đủ thực tế |
| `UNSAT` | Không tồn tại phép gán thỏa công thức theo lý thuyết và ràng buộc đã mã hóa | Có thể loại đường này trong mô hình |
| `UNKNOWN` | Solver chưa xác định được (ví dụ timeout, lý thuyết chưa hỗ trợ đầy đủ) | **Không** được coi là `UNSAT` hay chứng minh an toàn |

Ví dụ:

```text
Ràng buộc A:
    X >= 0 AND X < 3
    SAT: X = 0, 1 hoặc 2

Ràng buộc B:
    X > 10 AND X < 0
    UNSAT

Ràng buộc C:
    X >= 0 AND Y > X
    SAT: X = 0, Y = 1
```

**Quan trọng:** `SAT` của một công thức được mô hình hóa thiếu **không tự động chứng minh có lỗi thực**. Ví dụ, nếu công cụ coi một lời gọi thư viện trả giá trị tùy ý dù hợp đồng thư viện thực tế chặn điều đó, solver có thể tìm ra đầu vào cho một **đường giả**. Ngược lại, `UNSAT` chỉ đáng tin nếu các ràng buộc và ngữ nghĩa đã được mã hóa đúng, kể cả kiểu dữ liệu và hiệu ứng của lời gọi.

### 5.1. Mối quan hệ giữa mục tiêu kiểm tra và truy vấn solver

Để hỏi một lỗi có thể xảy ra tại vị trí `L`, engine thường kết hợp:

\[
\Phi_{\mathrm{reach}(L)} \land \Phi_{\mathrm{error}(L)}.
\]

Nếu kết quả `SAT`, có một trạng thái đầu vào **trong mô hình** đi đến `L` và thỏa điều kiện lỗi. Nếu `UNSAT` và mô hình bao phủ mọi đường thật liên quan, điều kiện lỗi đó **không xảy ra** tại `L`. Nếu `UNKNOWN` hoặc chưa khám phá đủ đường, chưa thể kết luận.

Ví dụ với phép chia:

```java
static int ratio(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Để tới phép chia, `Φ` chứa `denominator != 0`. Truy vấn cho lỗi `ArithmeticException` do chia cho 0 là:

```text
(D != 0) AND (D == 0)
```

Truy vấn này `UNSAT`. Cần nhớ phép chia số nguyên Java còn trường hợp `Integer.MIN_VALUE / -1`, kết quả theo quy định Java, nhưng **không ném lỗi chia cho 0**; trường hợp đó là vấn đề khác với truy vấn đang xét.

### 5.2. Điều kiện đường đi và phản ví dụ

Nếu truy vấn `SAT`, một mô hình có thể cho đầu vào cụ thể. Bộ phân tích có thể biến các giá trị đó thành kiểm thử, nhưng cần bảo đảm các đầu vào là **hợp lệ theo tiền điều kiện của ứng dụng** và trạng thái môi trường như database/file cũng được thiết lập phù hợp.

Đừng diễn giải mọi “đường đi có thể” như một trace có thể tái hiện ngay bằng một test unit đơn giản: chương trình có thể phụ thuộc mạng, thời gian, trạng thái heap, đa luồng hoặc native code chưa được mô hình hóa.

## 6. Ví dụ tìm NullPointerException bằng trạng thái ký hiệu

Xét phương thức:

```java
static int lengthAfterClear(String text, boolean clear) {
    if (text == null) {
        return 0;
    }
    if (clear) {
        text = null;
    }
    return text.length();
}
```

Đặt tham chiếu đầu vào là ký hiệu `R` và cờ đầu vào là `C`. Đường dẫn đến `text.length()` cần vượt qua kiểm tra đầu tiên, nên có `R != null`.

| Điểm trên đường | Môi trường ký hiệu liên quan | Điều kiện đường đi |
| --- | --- | --- |
| Entry | `text ↦ R, clear ↦ C` | `true` |
| Đi qua nhánh `text != null` | `text ↦ R` | `R != null` |
| Sau nhánh `clear == true` | `text ↦ null` | `R != null ∧ C` |
| Ở `text.length()` trên đường đó | Receiver `text = null` | `R != null ∧ C` |

Truy vấn lỗi của đường này là:

```text
(R != null) AND (C == true) AND (text_at_call == null)
```

Nó `SAT`. Chọn `text = "abc"`, `clear = true`: kiểm tra đầu tiên không trả về, nhánh thứ hai gán `null`, rồi `text.length()` ném `NullPointerException`. Đây là ví dụ có **nhân chứng đầu vào cụ thể**.

Đường `clear == false` giữ receiver `R != null`, do đó riêng đường đó không có NPE tại lời gọi. Một cảnh báo đúng nên thể hiện nhánh nào và phép gán nào làm giá trị trở thành `null`, thay vì chỉ gạch chân phương thức `length()`.

### Sửa theo hợp đồng nghiệp vụ

Nếu `clear` có nghĩa là trả độ dài của chuỗi trống, có thể viết:

```java
static int lengthAfterClear(String text, boolean clear) {
    if (clear || text == null) {
        return 0;
    }
    return text.length();
}
```

Điều kiện `clear || text == null` dùng đánh giá ngắn mạch: `text` chỉ được kiểm tra khi cần. Tại nhánh đi tới `length()`, phân tích có `clear == false ∧ text != null`, nên loại được đường NPE này.

**Không phải lỗi nào cũng nên trả `0`.** Có hệ thống cần ném `IllegalArgumentException` hoặc dùng một kiểu kết quả khác. Trạng thái ký hiệu giải thích đường lỗi; cách sửa phải tuân thủ hợp đồng API.

## 7. Khi có đối tượng, mảng, ngoại lệ và lời gọi hàm

Những ví dụ trên dùng biến số đơn giản. Với Java thực tế, trạng thái ký hiệu phải mô hình hóa **đối tượng trong heap**, tham chiếu có thể alias và ngoại lệ.

### 7.1. Tham chiếu và heap

```java
static int update(Box first, Box second) {
    first.value = 10;
    second.value = 20;
    return first.value;
}
```

Giả sử `Box` có trường `int value`. Nếu `first` và `second` trỏ cùng đối tượng, giá trị trả về có thể là `20`; nếu khác nhau, là `10`. Bộ thực thi ký hiệu muốn chính xác phải xét các ràng buộc tham chiếu:

```text
Nhánh A: first == second  -> return 20
Nhánh B: first != second  -> return 10
```

Còn có khả năng `first == null` hoặc `second == null` dẫn đến NPE tại phép ghi tương ứng, trừ khi hợp đồng loại trừ các trường hợp đó. Chỉ lưu môi trường `first ↦ R1, second ↦ R2` mà không theo dõi heap và quan hệ alias sẽ không đủ.

### 7.2. Mảng và ràng buộc chỉ số

```java
static int readAt(int[] values, int index) {
    return values[index];
}
```

Truy vấn “đọc mảng an toàn?” cần ít nhất:

```text
values != null
0 <= index
index < values.length
```

Một đường lỗi có thể đến từ `values == null` hoặc chỉ số ngoài khoảng. Bộ thực thi ký hiệu phải biết `length`, phép truy cập mảng và thứ tự kiểm tra lỗi của Java. Nếu mảng tượng trưng có kích thước chưa biết, số phần tử và nội dung của nó cần biểu diễn phù hợp, ví dụ bằng lý thuyết mảng của SMT hoặc một mô hình trừu tượng.

### 7.3. Ngoại lệ tạo thêm lối điều khiển

```java
static String firstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String result = reader.readLine();
    reader.close();
    return result;
}
```

`reader.readLine()` có thể ném `IOException` khiến `reader.close()` không chạy. Một analyzer bỏ qua cạnh ngoại lệ có thể **bỏ sót đường rò rỉ tài nguyên**. Nếu dùng `try-with-resources`, ngữ nghĩa cleanup phải được mô hình hóa trên cả đường trả về bình thường và đường ném ngoại lệ.

Điều kiện đường đi đôi khi gồm cả ràng buộc để một lời gọi **trả về bình thường** thay vì ném ngoại lệ. Engine có thể chọn khám phá cả nhánh lỗi và nhánh bình thường, hoặc dùng summary của API để giới hạn khả năng.

### 7.4. Lời gọi và hợp đồng thư viện

```java
static int length(String input) {
    String normalized = normalize(input);
    return normalized.length();
}
```

Nếu công cụ không thấy thân `normalize`, nó có thể:

- Dùng **hợp đồng** bảo đảm giá trị trả về không null nếu có bằng chứng đáng tin.
- Phân tích liên thủ tục vào thân `normalize` hoặc dùng *function summary*.
- Coi kết quả có thể null khi không đủ thông tin, dẫn đến một cảnh báo cần kiểm tra.

**Không được giả định an toàn chỉ dựa trên tên `normalize`.** Tương tự, một annotation `@NonNull` chỉ có giá trị trong phân tích nếu bộ kiểm tra hiểu quy ước, hợp đồng được thiết lập đúng và kết quả cần kiểm tra phù hợp.

## 8. Path explosion: vì sao không thể khám phá mọi đường đi?

Mỗi `if` độc lập có thể làm số đường đi tăng lên. Nếu có `n` nhánh Boolean độc lập và engine tách đường ở mỗi nhánh, trường hợp xấu có tới:

\[
2^n
\]

đường kết hợp khác nhau. Chỉ 20 nhánh độc lập đã có thể tạo hơn một triệu tổ hợp. Vòng lặp có số lần lặp phụ thuộc đầu vào, đệ quy, dynamic dispatch hoặc ngoại lệ làm không gian tìm kiếm còn lớn hơn.

```java
static int manyOptions(boolean a, boolean b, boolean c) {
    int result = 0;
    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;
    return result;
}
```

Ba nhánh độc lập sinh 8 tổ hợp đầu vào; chúng có thể trả các kết quả từ 0 đến 7. Một solver có thể cắt bớt các nhánh **mâu thuẫn**, nhưng không thể cắt bỏ những đường đều khả thi chỉ bằng việc kiểm tra `SAT`.

### 8.1. Các cách quản lý độ phức tạp

| Kỹ thuật | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Giới hạn độ sâu/bước/đường** | Dừng khi vượt ngân sách | Nhanh hơn nhưng có thể bỏ sót đường chưa khám phá |
| **Loop unrolling có giới hạn** | Khám phá vài lần lặp đầu | Có thể bỏ sót lỗi chỉ xảy ra sau nhiều vòng |
| **Path pruning bằng solver** | Bỏ nhánh có `Φ` không thỏa được | Phải trả chi phí truy vấn SMT; không cắt được nhánh khả thi |
| **State merging** | Gộp trạng thái ở điểm hội tụ, có thể dùng biểu thức `ite` | Giảm số nhánh nhưng công thức có thể phức tạp hơn và giảm tính dễ hiểu |
| **Function summaries** | Tái sử dụng quan hệ vào/ra của phương thức | Cần summary đúng với mọi ngữ cảnh liên quan |
| **Concolic execution** | Kết hợp chạy cụ thể và ràng buộc ký hiệu | Dễ khám phá đường có nhân chứng cụ thể, nhưng phạm vi thường bị giới hạn bởi các lần chạy |
| **Abstract interpretation/over-approximation** | Hợp nhiều trạng thái thành thông tin bảo thủ | Mở rộng phạm vi nhưng có thể phát sinh false positive |

**State merging** không nhất thiết tương đương phép `join` thô của một miền như interval. Một engine có thể giữ biểu thức điều kiện:

```text
x_after = ite(C, 1, 2)
```

trong đó `ite` là *if-then-else* ký hiệu. Cách này giữ được một số tương quan với `C` nhưng có thể tạo biểu thức lớn khi hợp nhất liên tục.

### 8.2. Giới hạn khám phá và phát biểu về kết quả

Nếu bộ phân tích đã kiểm tra 100 đường và không tìm lỗi, thông điệp đúng là **không thấy lỗi trên những đường đã khảo sát**, không phải “chương trình không có lỗi”. Với một công cụ cố gắng chứng minh an toàn, chỉ được đưa ra kết luận mạnh khi có cơ sở về **tính bao phủ** và **mô hình ngữ nghĩa** của mọi đường liên quan.

Đặc biệt, timeout/`UNKNOWN` từ solver không đồng nghĩa an toàn; cắt đường do ngân sách cũng không phải chứng minh rằng đường bị cắt không thể xảy ra.

## 9. Ngữ nghĩa Java và bytecode ảnh hưởng thế nào đến `Φ`?

Một đường đi trông hợp lý trên số nguyên toán học có thể không xảy ra theo ngữ nghĩa Java, hoặc ngược lại. Điều này ảnh hưởng trực tiếp đến độ tin cậy của cảnh báo.

### 9.1. Tràn số nguyên

```java
static boolean bigger(int x) {
    int y = x + 1;
    return y > x;
}
```

Nếu `x == Integer.MAX_VALUE`, phép cộng tràn và `y == Integer.MIN_VALUE`, nên hàm trả `false`. Không thể dùng ràng buộc trên số nguyên vô hạn `y = x + 1` rồi kết luận `y > x` đúng với mọi `int` Java.

Một solver sử dụng **bitvector 32 bit** mô hình hóa đúng phép cộng tràn. Một analyzer dùng số nguyên toán học muốn giữ tính đúng đắn có thể phải bổ sung ràng buộc không tràn hoặc xấp xỉ bảo thủ khi có thể tràn.

### 9.2. Thứ tự đánh giá và ngắn mạch

```java
static boolean hasText(String text) {
    return text != null && !text.isEmpty();
}
```

Ở nhánh đánh giá `text.isEmpty()`, `Φ` đã chứa `text != null`; vế phải `&&` không chạy khi vế trái sai. Nếu một biểu diễn trung gian vô tình đánh giá cả hai vế, công cụ có thể tạo đường NPE giả.

Tương tự, `a || b` chỉ đánh giá `b` khi `a` sai. Thứ tự các lời gọi có hiệu ứng phụ phải được giữ vì nó ảnh hưởng trạng thái ký hiệu trước các nhánh sau.

### 9.3. Các kiểu số và API phức tạp

- **`long`, `int`, `short`, `byte`:** kích thước bit và ép kiểu ảnh hưởng phép toán; phép chia cho 0 và dịch bit có các quy tắc riêng.
- **`float`/`double`:** `NaN`, `Infinity`, dấu của 0 và làm tròn khiến các phép biến đổi đại số thông thường có thể không hợp lệ.
- **String, collection, regex:** việc mô hình hóa thao tác của thư viện có thể cần lý thuyết chuỗi hoặc summary và thường làm solver khó hơn.
- **Reflection, native code, đa luồng:** đích gọi và trạng thái chia sẻ có thể không được mô hình hóa đầy đủ.
- **Bytecode JVM:** engine cần hiểu operand stack, local slots, nhánh, bảng ngoại lệ và dispatch; phép gán ký hiệu trên bytecode có thể dùng biến tạm IR thay vì tên biến mã nguồn.

Khi một công cụ dựa trên bytecode báo lỗi, vị trí cảnh báo có thể được ánh xạ về dòng nguồn nếu có metadata. Nhưng **vị trí gạch chân** không phải toàn bộ bằng chứng; cần xem các ràng buộc và chuỗi bước làm đường lỗi khả thi.

## 10. So sánh thực thi ký hiệu với phân tích luồng dữ liệu và diễn giải trừu tượng

| Khía cạnh | Dataflow/diễn giải trừu tượng điển hình | Thực thi ký hiệu theo đường đi |
| --- | --- | --- |
| Đơn vị thông tin | Trạng thái trừu tượng tại điểm CFG, thường được hợp nhất | Môi trường biểu thức ký hiệu + điều kiện cho từng đường |
| Tại nhánh | Tinh chỉnh và join theo miền đã chọn | Thường tách thành `Φ ∧ cond` và `Φ ∧ ¬cond` |
| Giá trị | Khoảng, nullability, tập định nghĩa, nhãn taint, v.v. | Công thức theo đầu vào, heap và trạng thái đường |
| Vòng lặp | Lặp đến fixed point, có thể widening | Khám phá đường, thường phải giới hạn unrolling hoặc dùng tóm tắt/invariant |
| Điểm mạnh | Mở rộng tới nhiều điểm mã, cho kết luận bảo thủ khi mô hình đúng | Giải thích đường lỗi và sinh nhân chứng đầu vào có thể kiểm tra |
| Khó khăn | Join làm mất tương quan, tạo cảnh báo dư | Path explosion và bài toán SMT khó/không được hỗ trợ |

Ranh giới giữa hai phương pháp **không tuyệt đối**. Nhiều engine dùng symbolic execution cùng abstract interpretation, state merging, summary hoặc SAT/SMT để cân bằng quy mô và độ chính xác. Một analyzer có thể dùng môi trường ký hiệu nhưng vẫn hợp nhất nhiều đường bằng thông tin trừu tượng.

Hãy chú ý sự khác biệt giữa **đường đi có thể xảy ra theo CFG** và **đường đi có thể thỏa mãn ràng buộc dữ liệu**. CFG cho biết hướng rẽ có cấu trúc; `Φ` và solver cho phép loại những tổ hợp điều kiện không thể đúng đồng thời.

## 11. Đọc cảnh báo và dùng trong IDE, build, CI

Khi công cụ báo một lỗi theo đường đi, thay vì chỉ nhìn dòng cuối, hãy đọc toàn bộ **đường chứng cứ**:

1. **Nguồn đầu vào:** ký hiệu nào đại diện cho tham số, kết quả API hoặc dữ liệu không tin cậy?
2. **Phép gán và biến đổi:** biểu thức ký hiệu thay đổi ở những câu lệnh nào?
3. **Điều kiện đường đi:** cần các nhánh nào đồng thời đúng để đi đến lỗi?
4. **Vị trí lỗi:** điều kiện gây lỗi là gì (receiver null, chia cho 0, index ngoài mảng, resource chưa đóng, dữ liệu taint vào sink)?
5. **Tính khả thi:** solver có `SAT`, `UNSAT` hay `UNKNOWN`? Nhân chứng đầu vào có hợp lệ theo hợp đồng không?
6. **Độ đầy đủ của mô hình:** có bỏ qua overflow, exception, alias, lời gọi thư viện hoặc môi trường không?
7. **Hành động:** sửa nguyên nhân, chạy test và phân tích lại; suppress có lý do khi xác minh được false positive.

### Ví dụ đánh giá hai cảnh báo

| Cảnh báo | Bằng chứng cần tìm | Kết luận có căn cứ |
| --- | --- | --- |
| “`text.length()` có thể NPE” | Đường đến đó còn `text == null` không; phép gán ở đâu; `Φ` có `SAT` không? | Có thể xác nhận bằng nhân chứng `text="a", clear=true` trong ví dụ ở trên. |
| “Nhánh trong `x > 0` và `x <= 0` có thể chạy” | Hai điều kiện ràng buộc **cùng một giá trị `X`** không bị ghi đè hay thay đổi ở giữa | Truy vấn `UNSAT`; cảnh báo nhánh khả thi là không có cơ sở trong mô hình này. |

Trong IDE, một số công cụ chạy phân tích giới hạn trong phương thức để phản hồi nhanh. Trong build/CI, có thể dành thêm ngân sách thời gian cho phân tích liên thủ tục, dependency, bytecode hoặc đường đi bảo mật. Cần kiểm tra cấu hình thực tế: **`mvn verify` hay `gradlew check` không tự kích hoạt mọi analyzer thực thi ký hiệu**; các plugin/tác vụ liên quan phải được cấu hình.

Nếu dự án có nhiều cảnh báo, ưu tiên những vấn đề có **đường đi rõ, điều kiện thỏa được, tác động cao và khả năng tái hiện**. Nhưng đừng tuyệt đối hóa `SAT`: một model chỉ hữu ích khi những hợp đồng và ngữ nghĩa mà solver sử dụng phù hợp với chương trình thật.

## 12. Bài tập tự luyện có đáp án

### Bài 1. Cập nhật môi trường ký hiệu

```java
static int calculate(int x) {
    int a = x + 2;
    int b = a * 3;
    return b - a;
}
```

**Câu hỏi:** Với ký hiệu đầu vào `X` và `Φ=true`, môi trường ký hiệu của `a` và `b` trước `return` là gì? Biểu thức trả về là gì?

**Đáp án:** `σ(a) = X + 2`; `σ(b) = 3(X + 2)`; kết quả là `3(X+2)-(X+2) = 2(X+2)` trong ký hiệu toán học. Với `int` Java, các biểu thức tính theo bitvector 32 bit; phép biến đổi đại số này vẫn tương đương theo số học modulo `2^32` cho biểu thức đang xét.

### Bài 2. Lập điều kiện cho ba đường

```java
static int select(int x) {
    if (x < 0) return -1;
    if (x == 0) return 0;
    return 1;
}
```

**Câu hỏi:** Viết `Φ` tại ba điểm `return`.

**Đáp án:** `P1: X < 0`; `P2: X ≥ 0 ∧ X == 0` (rút gọn thành `X == 0`); `P3: X ≥ 0 ∧ X != 0` (rút gọn thành `X > 0`). Ba đường bao phủ mọi giá trị `int`, không chồng nhau.

### Bài 3. Nhánh không thể tới

```java
static boolean unreachable(int n) {
    if (n >= 10) {
        if (n < 5) return true;
    }
    return false;
}
```

**Câu hỏi:** Truy vấn solver để tới `return true` là gì và kết quả nào?

**Đáp án:** `N ≥ 10 ∧ N < 5`, là `UNSAT` với `int` Java. Không có đầu vào có thể đi tới `return true` nếu `n` không thay đổi giữa hai điều kiện.

### Bài 4. Nhân chứng gây NPE

```java
static int broken(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

**Câu hỏi:** Tìm một đầu vào gây NPE và viết `Φ` đường đó.

**Đáp án:** `text = "hi", reset = true`. `Φ = (R != null) ∧ (C == true)`; sau phép gán `text = null`, receiver ở lời gọi là `null`. Đây là đường khả thi.

### Bài 5. Số đường và giới hạn khám phá

Một hàm có 8 nhánh `if` độc lập, mỗi nhánh có thể đúng hoặc sai.

**Câu hỏi:** Có tối đa bao nhiêu tổ hợp quyết định? Nếu engine dừng sau khi khám phá 20 đường và không thấy lỗi, có chứng minh hàm an toàn không?

**Đáp án:** Có thể có `2^8 = 256` tổ hợp. Khảo sát 20 đường không chứng minh 236 đường còn lại an toàn. Cần biết mức độ bao phủ, những nhánh có bị loại bằng `UNSAT` hay không và tính đúng của mô hình.

### Bài 6. Tràn số phá kết luận ký hiệu

```java
static boolean increasing(int x) {
    return x + 1 > x;
}
```

**Câu hỏi:** Dùng số nguyên toán học vô hạn có kết luận đúng cho mọi `int` Java không? Đầu vào nào phản ví dụ?

**Đáp án:** Không. `x = Integer.MAX_VALUE` khiến `x+1` tràn về `Integer.MIN_VALUE`, nên trả `false`. Solver phải xét bitvector 32 bit hoặc điều kiện loại trừ overflow.

### Bài 7. Alias và trạng thái heap

```java
static int read(Box a, Box b) {
    a.value = 1;
    b.value = 2;
    return a.value;
}
```

**Câu hỏi:** Nếu giả định `a` và `b` khác null, những ràng buộc nào phân biệt hai giá trị trả về?

**Đáp án:** `a == b` dẫn đến giá trị `2`; `a != b` dẫn đến giá trị `1`. Chỉ theo dõi biến cục bộ mà không biểu diễn heap và alias là không đủ.

## 13. Những điểm cần nhớ

1. **Trạng thái ký hiệu** gồm vị trí chương trình, ánh xạ biến sang biểu thức ký hiệu, điều kiện đường đi và có thể cả heap, stack lời gọi, trạng thái ngoại lệ.
2. **Điều kiện đường đi** là tích lũy ràng buộc theo những nhánh đã chọn; khi fork một nhánh `if`, hai phía nhận `Φ∧cond` và `Φ∧¬cond`.
3. **Solver** kiểm tra `SAT/UNSAT/UNKNOWN`. `UNSAT` loại được đường trong mô hình; `SAT` có thể cho nhân chứng, nhưng còn phụ thuộc mô hình và hợp đồng.
4. **Phép gán** cập nhật môi trường ký hiệu, nhưng không nhất thiết thay đổi `Φ`; **nhánh** thường bổ sung ràng buộc.
5. **Path explosion** khiến việc khám phá mọi đường không khả thi ở chương trình lớn; giới hạn, state merging, summary hoặc kết hợp abstract interpretation đều có đánh đổi.
6. **Java không phải số nguyên toán học vô hạn**: tràn số, ngoại lệ, heap/alias, thư viện và ngắn mạch có thể thay đổi đường đi và giá trị.
7. Khi đọc cảnh báo, hãy lần theo **đầu vào → biểu thức → điều kiện đường đi → truy vấn lỗi** trước khi kết luận đó là bug hay false positive.

**Kết luận:** Trạng thái ký hiệu giải thích **chương trình đang biết gì** về các giá trị; điều kiện đường đi giải thích **đầu vào nào có thể dẫn đến điểm mã hiện tại**. Hai thành phần này, kết hợp với một solver và mô hình ngữ nghĩa Java đủ chính xác, cho phép phân tích tĩnh đi xa hơn việc khớp mẫu mã nguồn để tìm đường lỗi có nhân chứng. Tuy nhiên, muốn áp dụng hiệu quả trong IDE, build và CI phải luôn cân bằng độ bao phủ, chi phí giải ràng buộc và mức độ tin cậy của mô hình.
