# Lan truyền hằng và tập giá trị có thể xuất hiện

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java bằng đồ thị luồng điều khiển (CFG), phân tích luồng dữ liệu và diễn giải trừu tượng để phát hiện lỗi, nguy cơ bảo mật và các vấn đề chất lượng mã. Một câu hỏi quan trọng là: **tại một dòng lệnh, biến có thể nhận những giá trị nào?**

Nếu công cụ chứng minh `x` luôn bằng `5`, nó có thể tính trước `x + 3 = 8` hoặc loại một nhánh không thể thực hiện. Nếu công cụ chỉ biết `x` thuộc tập `{0, 5}`, kết luận đúng phải giữ **cả hai khả năng**; không được tự ý chọn một giá trị. Từ bài toán đó xuất hiện hai kỹ thuật gần nhau:

- **Lan truyền hằng (constant propagation):** xác định biến hoặc biểu thức **chắc chắn** bằng một giá trị hằng tại từng điểm chương trình.
- **Phân tích tập giá trị có thể xuất hiện (possible-value analysis / value-set analysis):** xấp xỉ **tập các giá trị** biến có thể nhận, để giữ nhiều khả năng thay vì chỉ một hằng.

Bài học thuộc chương **Luồng dữ liệu** giải thích miền trừu tượng, hàm truyền, phép hợp thông tin, vòng lặp, giới hạn tính chính xác và cách vận dụng trong phân tích Java tại IDE, build và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thông tin **chắc chắn bằng một hằng** với thông tin **có thể thuộc một tập giá trị**.
2. Tính lan truyền hằng qua phép gán, biểu thức, nhánh và điểm hợp luồng trong CFG.
3. Giải thích miền `UNREACHABLE / CONST(c) / UNKNOWN`, phép `join` và ý nghĩa điểm cố định.
4. Xây dựng ví dụ với tập giá trị hữu hạn, nhận ra khi nào cần dùng khoảng giá trị, miền ký hiệu hoặc trừu tượng hóa khác.
5. Dùng kết quả phân tích để đánh giá đường đi khả thi, lỗi chia cho 0, mảng ngoài biên và các cảnh báo về đầu vào.
6. Nhận diện nguồn tạo **false positive** và **false negative** khi công cụ xử lý Java, bytecode, đối tượng, thư viện và luồng điều khiển.

## 2. Vì sao cần phân tích giá trị thay vì chỉ đọc câu lệnh?

Xét phương thức Java:

```java
static int calculate(boolean discounted) {
    int price = 100;
    int fee;

    if (discounted) {
        fee = 10;
    } else {
        fee = 10;
    }

    int total = price + fee;
    return total;
}
```

Người đọc có thể kết luận `total` luôn là `110`, bất kể `discounted`. Công cụ cũng có thể suy ra điều đó mà **không cần thực thi phương thức**: cả hai nhánh đều gán `fee = 10`, rồi `price + fee = 100 + 10`.

Đổi nhánh `else` thành `fee = 20`:

```java
static int calculate(boolean discounted) {
    int price = 100;
    int fee;

    if (discounted) {
        fee = 10;
    } else {
        fee = 20;
    }

    return price + fee;
}
```

Bây giờ `fee` **không phải hằng duy nhất** ở điểm `return`. Hai kết luận hợp lệ với độ chi tiết khác nhau là:

- Lan truyền hằng: `price = 100`, `fee = UNKNOWN`, kết quả `UNKNOWN`.
- Phân tích tập giá trị: `price ∈ {100}`, `fee ∈ {10, 20}`, kết quả `∈ {110, 120}`.

Thông tin `UNKNOWN` của miền lan truyền hằng không có nghĩa chương trình chạy với giá trị tùy ý; nó chỉ cho biết **miền phân tích này không biểu diễn được một hằng duy nhất**. Một miền giàu thông tin hơn có thể biểu diễn hai giá trị một cách an toàn.

## 3. CFG, trạng thái và hàm truyền

Phân tích luồng dữ liệu vận hành trên **đồ thị luồng điều khiển** (CFG): mỗi cạnh biểu diễn cách chương trình **có thể** chuyển giữa các lệnh hoặc khối lệnh. Trên mỗi điểm, analyzer giữ một **trạng thái trừu tượng** ánh xạ tên biến/giá trị sang thông tin đã biết.

Ví dụ, sau:

```java
int a = 4;
int b = a + 2;
```

trạng thái có thể được ghi:

```text
{ a -> CONST(4), b -> CONST(6) }
```

Sau một lời gán `a = 9`, trạng thái mới là `{ a -> CONST(9), b -> CONST(6) }`. Phân tích **nhạy theo luồng (flow-sensitive)** phân biệt trạng thái trước và sau phép gán, tránh suy luận rằng `b` tự thay đổi khi `a` bị gán lại. Trong Java, biến nguyên thủy kiểu `int` được truyền bằng giá trị.

Một **hàm truyền (transfer function)** diễn tả tác động của một khối/lệnh lên thông tin:

```text
state_out = transfer(statement, state_in)
```

Ví dụ:

| Câu lệnh | Trước lệnh | Sau lệnh |
| --- | --- | --- |
| `x = 4;` | `x = UNKNOWN` | `x = CONST(4)` |
| `y = x + 3;` | `x = CONST(4)` | `y = CONST(7)` |
| `x = externalInput();` | `x = CONST(4)` | `x = UNKNOWN` nếu chưa có mô hình lời gọi |
| `z = y * 2;` | `y = CONST(7)` | `z = CONST(14)` |
| `y = z - 14;` | `z = CONST(14)` | `y = CONST(0)` |

Đây là phép **đánh giá trừu tượng**: thực hiện phép toán trên những gì biết về giá trị, không lấy dữ liệu thực của tất cả lần chạy.

## 4. Miền trừu tượng của lan truyền hằng

Một miền kinh điển cho mỗi giá trị nguyên gồm:

1. **`⊥` — UNREACHABLE:** chưa có đường thực thi khả thi tới điểm đó trong mô hình (hoặc trạng thái khởi tạo chưa tới được, tùy cách thiết kế thuật toán).
2. **`CONST(c)`:** mọi lần thực thi **được xét** tới điểm này đều có giá trị bằng hằng `c`.
3. **`⊤` — UNKNOWN / NOT_A_CONSTANT:** không chứng minh được một hằng duy nhất; giá trị có thể khác nhau.

Với `int`, `c` là một giá trị Java `int` cụ thể. Ký hiệu `⊥` và `⊤` mang nghĩa của **miền trừu tượng**, không phải các giá trị `null` hoặc từ khóa Java.

### 4.1. Thứ tự độ chính xác và phép hợp `join`

Trong thứ tự thông tin thường dùng:

```text
             UNKNOWN (⊤)
            /     |     \
       CONST(0) CONST(1) CONST(2) ... CONST(c)
            \     |     /
          UNREACHABLE (⊥)
```

Mỗi `CONST(c)` chính xác hơn `UNKNOWN`; `⊥` biểu diễn không có giá trị tới được. Các `CONST(c)` **khác nhau không so sánh được** theo thứ tự này.

Khi hai luồng điều khiển hợp lại, dùng phép `join` để giữ tất cả khả năng:

| Phép hợp | Kết quả | Giải thích |
| --- | --- | --- |
| `⊥ ⊔ CONST(5)` | `CONST(5)` | Đường không tới được không thêm khả năng |
| `CONST(5) ⊔ CONST(5)` | `CONST(5)` | Cùng một giá trị trên hai đường |
| `CONST(5) ⊔ CONST(7)` | `⊤` | Không còn một hằng duy nhất |
| `CONST(5) ⊔ ⊤` | `⊤` | Luồng chưa biết giá trị có thể tạo nhiều khả năng |
| `⊤ ⊔ ⊤` | `⊤` | Không thêm thông tin cụ thể |

Khi phân tích một biến có thể có giá trị bất kỳ từ đầu vào phương thức, **khởi tạo nó là `⊤`**, không phải `⊥`. `⊥` dành cho đường không tới được hoặc trạng thái chưa xuất hiện theo quy ước của phân tích. Nhầm hai ký hiệu có thể tạo kết luận sai, ví dụ coi biến chưa biết thành biến không thể tồn tại.

### 4.2. Phép toán trên hằng

Quy tắc an toàn phổ biến:

```text
CONST(a) + CONST(b) -> CONST(javaIntAdd(a, b))
CONST(a) * CONST(b) -> CONST(javaIntMultiply(a, b))
CONST(a) + UNKNOWN  -> UNKNOWN        (theo miền cơ bản)
```

Khi suy luận cho Java `int`, phép tính phải dùng **đúng ngữ nghĩa Java**, kể cả tràn số nguyên 32 bit. Ví dụ:

```java
int x = Integer.MAX_VALUE;
int y = x + 1;
```

Kết quả Java `int` của `y` là `Integer.MIN_VALUE` vì phép cộng tràn theo số học bổ sung hai 32 bit. Một analyzer tính bằng số nguyên toán học vô hạn rồi kết luận `y = 2147483648` sẽ **không phản ánh đúng giá trị `int` Java**.

Với phép chia, nếu mẫu số chắc chắn bằng 0, phép chia số nguyên có thể ném `ArithmeticException`; không được tự tạo `CONST(result)` như thể có đường thực thi bình thường tiếp tục. Với `float`/`double`, cần xét `NaN`, vô cực, `-0.0` và ngữ nghĩa dấu phẩy động thay vì áp dụng nguyên xi quy tắc số nguyên.

## 5. Lan truyền hằng qua nhánh và điểm hợp

Quay lại ví dụ `fee` bằng 10 ở cả hai nhánh:

```mermaid
flowchart TD
    E["price = 100"] --> C{"discounted?"}
    C -->|true| T["fee = 10"]
    C -->|false| F["fee = 10"]
    T --> J["join: fee = CONST(10)"]
    F --> J
    J --> R["total = 110; return total"]
```

Tính từng bước:

1. Tại `E`: `price = CONST(100)`.
2. Tại `T`: `fee = CONST(10)`; tại `F`: `fee = CONST(10)`.
3. Tại `J`: `CONST(10) ⊔ CONST(10) = CONST(10)`.
4. Tại `R`: `total = CONST(110)`.

Nếu `F` gán `fee = 20`, kết quả ở `J` là `UNKNOWN` trong miền lan truyền hằng. Sự khác biệt thể hiện rõ:

| Hai đường đi tới một điểm | Lan truyền hằng | Tập giá trị |
| --- | --- | --- |
| `x = 3`, `x = 3` | `CONST(3)` | `{3}` |
| `x = 3`, `x = 8` | `UNKNOWN` | `{3, 8}` |
| `x = 3`, đường còn lại không tới được | `CONST(3)` | `{3}` |
| `x = 3`, đường còn lại từ dữ liệu bất kỳ | `UNKNOWN` | Tập giá trị rộng/chưa biết |

### 5.1. Cạnh nhánh và lọc trạng thái

Một phân tích nhạy theo điều kiện có thể dùng `if (x == 4)` để **lọc** các giá trị tại nhánh `true` và `false`. Với `x ∈ {4, 7}` trước điều kiện:

- Nhánh `true`: `x ∈ {4}`.
- Nhánh `false`: `x ∈ {7}`.

Nếu phân tích chỉ làm việc ở cấp block và **không dùng điều kiện để thu hẹp miền**, nó có thể giữ `x ∈ {4, 7}` trên cả hai nhánh, tạo đường đi dư. Khả năng thu hẹp này phụ thuộc kỹ thuật và mức nhạy của công cụ, không tự động có ở mọi analyzer.

## 6. Tập giá trị có thể xuất hiện: miền giàu thông tin hơn

Lan truyền hằng ghi được **một giá trị duy nhất** hoặc `UNKNOWN`. **Value-set analysis** có thể giữ tập giá trị hữu hạn:

```text
V(x) = {1, 4, 9}
V(y) = {0, 2}
V(x + y) ⊆ {1, 3, 4, 6, 9, 11}
```

Với các toán hạng độc lập và chỉ xét phép cộng không có ràng buộc khác, analyzer có thể tính tập bằng cách kết hợp mọi cặp:

```text
addSets(A, B) = { javaIntAdd(a, b) | a ∈ A, b ∈ B }
```

Trong ví dụ, tập sáu giá trị trên là kết quả của phép kết hợp chéo. Tuy nhiên, nếu `x` và `y` **có quan hệ với nhau**, không phải mọi cặp đều khả thi. Tính tích Descartes vẫn tạo một **xấp xỉ trên** an toàn về khả năng, nhưng có thể chứa giá trị không bao giờ xảy ra.

### 6.1. Miền tập hợp, phép hợp và giới hạn kích thước

Về mặt lý thuyết, có thể dùng `P(Int32)` (tập con các giá trị `int` Java). Vì `int` có quá nhiều khả năng, lưu chính xác mọi tập là không thực tế.

Một miền thực dụng thường chỉ giữ tập có tối đa `K` phần tử:

```text
VALUES({2, 4})
VALUES({1, 3, 5})
TOP_VALUES (quá rộng / chưa biết)
BOTTOM_VALUES (không có trạng thái tới được)
```

Ví dụ với `K = 3`:

```text
{1, 2} union {2, 3} = {1, 2, 3}
{1, 2, 3} union {4} = TOP_VALUES
```

Đây là **chính sách trừu tượng hóa**, không có nghĩa biến tự nhiên nhận mọi giá trị khi xuất hiện giá trị thứ tư. `TOP_VALUES` nói rằng miền này **đã đánh mất độ chi tiết**. Việc nâng lên `TOP` giúp giới hạn chi phí và hỗ trợ hội tụ, đổi lại có thể tăng cảnh báo dư.

### 6.2. Tập giá trị so với khoảng giá trị

Với `x ∈ {-5, 5}`:

- **Tập hữu hạn:** `{-5, 5}` — biết chắc `x != 0`.
- **Khoảng (interval):** `[-5, 5]` — bao gồm cả 0 dù thực tế không có.
- **Lan truyền hằng:** `UNKNOWN` — không giữ được một hằng duy nhất.

Nếu kiểm tra `10 / x`, một interval analyzer có thể cảnh báo “mẫu số có thể bằng 0”; đó có thể là **false positive** khi biết chính xác chỉ có `-5` hoặc `5`. Value-set hữu hạn có thể loại cảnh báo ấy trong ví dụ.

Ngược lại, với biến chạy từ 0 tới 1000000, biểu diễn `[0, 1000000]` có thể gọn hơn rất nhiều so với liệt kê một triệu lẻ một giá trị. **Không có một miền trừu tượng phù hợp nhất cho mọi bài toán.**

| Miền | Ví dụ thông tin | Ưu điểm | Giới hạn điển hình |
| --- | --- | --- | --- |
| Hằng | `CONST(7)` hoặc `UNKNOWN` | Rẻ, đơn giản, mạnh cho tính trước biểu thức | Mất thông tin khi có hơn một giá trị |
| Tập hữu hạn | `{2, 4, 8}` | Giữ chính xác vài khả năng rời rạc | Tập có thể tăng rất lớn |
| Khoảng | `[0, 100]` | Gọn với miền liên tục | Mất “lỗ” trong tập, ví dụ thiếu 0 |
| Dấu (sign) | `NEGATIVE`, `ZERO`, `POSITIVE` | Phù hợp kiểm tra đơn giản theo dấu | Không biết trị số cụ thể |
| Nullness | `NULL`, `NONNULL`, `MAYBE_NULL` | Hữu ích cho Java reference | Không biểu diễn giá trị chi tiết |
| Quan hệ/điều kiện | `x < y`, `x == y + 1` | Giữ phụ thuộc giữa biến | Chi phí cao, khó mở rộng |

## 7. Thuật toán lan truyền trên CFG và điểm cố định

Với mỗi basic block `B`, ta tính trạng thái trước và sau:

```text
IN[B]  = JOIN(OUT[P] với mọi tiền nhiệm P của B)
OUT[B] = TRANSFER_B(IN[B])
```

Hàm `JOIN` hợp thông tin trên **các đường đi có thể tới B**. Trong phân tích tiến (*forward may-analysis*), phép hợp phải giữ mọi khả năng, ví dụ `CONST(3) ⊔ CONST(7) = UNKNOWN`; trong miền tập giá trị, nó thường là phép hợp tập rồi trừu tượng hóa.

Ví dụ thuật toán **worklist**:

```text
Khởi tạo state tại entry từ tham số và các tiền điều kiện đã biết.
Đánh dấu các block khác chưa tới được (BOTTOM).
Đưa entry vào worklist.

while worklist không rỗng:
    B = lấy một block ra
    new_in = JOIN(OUT của những tiền nhiệm khả dĩ)
    new_out = TRANSFER_B(new_in)
    if new_out khác OUT[B]:
        OUT[B] = new_out
        đưa những block kế tiếp của B vào worklist

Khi worklist rỗng: kết quả đã ổn định theo miền đang dùng.
```

Đây là **mã giả**: triển khai thực tế cần xử lý trạng thái entry, điều kiện cạnh và lịch thăm block cẩn thận. Phân tích chính xác hơn có thể giữ trạng thái **trên mỗi cạnh** để lọc theo điều kiện `if`, thay vì chỉ giữ một trạng thái gộp cho cả block.

### 7.1. Vòng lặp đòi phân tích nhiều lượt

```java
static int countToThree() {
    int n = 0;
    while (n < 3) {
        n++;
    }
    return n;
}
```

Ở đầu vòng lặp, `n` có thể bằng `0`, `1`, `2`, `3` theo những lượt thực thi khác nhau; khi điều kiện `n < 3` sai, trả về `3`.

- **Lan truyền hằng cơ bản:** ở header, thông tin từ `n = 0` gặp thông tin từ cạnh quay lại; khi có nhiều giá trị khác nhau, nó có thể thành `UNKNOWN` và không chứng minh được giá trị trả về bằng 3.
- **Miền tập hữu hạn kèm lọc điều kiện:** có thể lần lượt giữ `{0}`, `{0,1}`, `{0,1,2}`, `{0,1,2,3}`, rồi trên cạnh `false` của `n < 3` suy ra `n = 3`.
- **Miền khoảng:** có thể suy ra các cận hữu ích nếu phân tích và phép lọc điều kiện đủ chính xác, nhưng kết quả phụ thuộc thuật toán và quy tắc widening.

Thông tin ở header chịu ảnh hưởng của **cả đường vào lần đầu và cạnh quay lại (back edge)**. Nếu chỉ đi qua CFG một lần mà không lặp lại khi trạng thái đổi, analyzer có thể bỏ lỡ những giá trị phát sinh ở các lượt sau.

### 7.2. Vì sao cần bảo đảm hội tụ?

Vòng lặp:

```java
int n = 0;
while (moreWork()) {
    n++;
}
```

có thể khiến tập giá trị `n` lớn dần theo số lượt. Với miền tập hữu hạn được giới hạn kích thước, analyzer có thể nâng lên `TOP` khi vượt ngưỡng. Với miền khoảng không có chặn hữu hạn được giữ rõ ràng, thuật toán có thể dùng **widening** để đạt điểm cố định trong thời gian hữu hạn.

**Điểm cố định** là trạng thái mà việc áp dụng các phương trình luồng dữ liệu tiếp tục không làm kết quả trừu tượng thay đổi. Đây là điểm cố định **trong miền phân tích**, không phải lời khẳng định chương trình thật đã ngừng lặp.

## 8. Phân biệt lan truyền hằng và constant folding của compiler

Hai khái niệm thường xuất hiện cùng nhau nhưng không đồng nhất:

- **Constant folding:** tính trước một biểu thức mà toán hạng đã biết, ví dụ `3 * 4` thành `12`.
- **Constant propagation:** đưa thông tin giá trị hằng của biến qua các lệnh và các đường điều khiển, từ đó tạo cơ hội cho constant folding.

Ví dụ:

```java
int rate = 4;
int base = rate * 3;
int tax = base + 2;
```

Lan truyền cho biết `rate = 4`, từ đó tính `base = 12` rồi `tax = 14`. Nhưng **phân tích tĩnh để phát cảnh báo** và **tối ưu hóa compiler** có mục đích khác nhau: analyzer có thể giữ nguyên mã và chỉ dùng kết quả để chứng minh nhánh bất khả thi; compiler có thể biến đổi chương trình nếu bảo toàn ngữ nghĩa.

Trong Java còn có khái niệm **compile-time constant expression** và **constant variable** theo đặc tả ngôn ngữ. Không phải mọi giá trị mà analyzer chứng minh hằng ở một điểm đều là *constant expression* được Java compiler xử lý theo quy tắc của ngôn ngữ. Ví dụ, tham số được suy ra bằng 5 trên một đường gọi cụ thể vẫn không tự biến thành khai báo `static final` hoặc hằng thời điểm biên dịch.

## 9. Phân tích độ chính xác: nhạy theo đường đi và quan hệ biến

Ngay cả value-set analysis cũng có thể tạo giá trị **không thật sự xuất hiện** nếu nó gộp các trạng thái có quan hệ:

```java
static int correlated(boolean flag) {
    int x;
    int y;
    if (flag) {
        x = 1;
        y = 10;
    } else {
        x = 2;
        y = 20;
    }
    return x + y;
}
```

Giá trị trả về thật chỉ thuộc `{11, 22}`. Nhưng nếu chỉ lưu **tập của từng biến riêng rẽ** tại điểm hợp:

```text
x ∈ {1, 2}
y ∈ {10, 20}
```

thì phép cộng kết hợp chéo có thể suy ra `{11, 12, 21, 22}`. Hai giá trị `12` và `21` là **khả năng giả** sinh ra do đánh mất quan hệ giữa `x` và `y`. Đây là một **xấp xỉ trên** an toàn cho tập giá trị có thể xảy ra, nhưng có thể gây false positive.

Để giữ thông tin `(x, y) ∈ {(1,10), (2,20)}`, cần biểu diễn trạng thái có tương quan, phân tích nhạy theo đường đi, hoặc miền quan hệ (*relational abstract domain*). Các lựa chọn này thường tốn chi phí hơn.

### 9.1. Cạnh khả thi khác với cạnh được dựng trên CFG

```java
int x = 4;
if (x == 9) {
    dangerousOperation();
}
```

Lan truyền hằng suy ra điều kiện `4 == 9` luôn sai và có thể loại nhánh trong mô hình. Khi công cụ chưa lan truyền được `x`, nhánh đó vẫn có thể hiện trong CFG và tạo cảnh báo trên một **đường không khả thi**.

Ngược lại, nếu analyzer **khẳng định sai** một giá trị hằng do mô hình thiếu tác dụng phụ hoặc nhầm alias, nó có thể cắt bỏ đường lỗi thật. Vì vậy, bảo toàn mọi giá trị có thể xảy ra (*sound over-approximation* theo giả định rõ ràng) quan trọng khi dùng kết quả để loại cảnh báo hoặc xác nhận an toàn.

## 10. Những điểm đặc biệt của Java

### 10.1. Local variables, fields và alias

Local `int` đơn giản dễ phân tích hơn trường của đối tượng:

```java
final class Holder {
    int value;
}

static int readAfterUpdate(Holder a, Holder b) {
    a.value = 7;
    return b.value;
}
```

Nếu `a == b`, giá trị trả về là 7. Nếu `a != b`, kết quả là giá trị hiện tại của `b.value`, có thể khác 7. Phân tích chỉ nhìn tên biến mà không xét **alias/points-to analysis** sẽ không thể suy ra chính xác.

Với field, mảng, collection, `volatile` hoặc chia sẻ đối tượng qua các luồng, giá trị còn phụ thuộc trạng thái heap, đồng bộ và lời gọi ngoài phạm vi. Analyzer có thể phải **quên hằng** tại một điểm thay đổi heap không được mô hình hóa để tránh kết luận sai.

### 10.2. Lời gọi phương thức và liên thủ tục

```java
static int twice(int x) {
    return x * 2;
}

static int caller() {
    return twice(6);
}
```

Phân tích liên thủ tục có thể suy ra `caller() = 12` khi biết ngữ nghĩa `twice`. Phân tích chỉ trong một phương thức (*intraprocedural*) có thể coi kết quả của `twice(6)` là `UNKNOWN`, nếu không có **method summary**.

Với gọi qua interface, reflection, native method, dependency injection hoặc thư viện chưa được mô hình hóa, việc biết những giá trị trả về khả dĩ khó hơn. Kết luận chỉ đáng tin trong **phạm vi lớp, classpath, entry point và giả định** mà công cụ dùng.

### 10.3. Ngoại lệ và nhánh không tiếp tục bình thường

```java
static int divide(int denominator) {
    int numerator = 10;
    return numerator / denominator;
}
```

Nếu `denominator = 0`, lời chia số nguyên ném `ArithmeticException` thay vì trả về giá trị. Khi phân tích cùng CFG với các cạnh **normal/exceptional**, giá trị ở điểm `return` chỉ đến từ đường không ném ngoại lệ. Không được gán một hằng kết quả cho đường chia cho 0.

Tương tự, `try`/`catch`/`finally`, `break`, `continue` và `return` ảnh hưởng những trạng thái có thể đến từng block. Bỏ qua luồng ngoại lệ có thể làm sai cả phân tích tính đúng lẫn bảo mật.

### 10.4. Dữ liệu ngoài chương trình

```java
String region = System.getenv("APP_REGION");
```

Giá trị `region` phụ thuộc cấu hình lúc chạy. Việc thấy tên biến `region` hoặc một giá trị trong bản chạy thử **không chứng minh giá trị ấy là hằng trong mọi môi trường**. Phân tích có thể dùng tập giá trị từ cấu hình triển khai được chứng thực, hoặc giữ `UNKNOWN` nếu không có cơ sở.

## 11. Ứng dụng vào phát hiện lỗi và bảo mật

### 11.1. Chia cho 0

```java
static int ratio(boolean useDefault) {
    int denominator = useDefault ? 2 : 0;
    return 100 / denominator;
}
```

Tập giá trị của `denominator` là `{0, 2}`. Có đường gây `ArithmeticException` khi `useDefault == false`. Lan truyền hằng cơ bản chỉ nhận `UNKNOWN`; value-set analysis có thể cho thấy **0 là một khả năng cụ thể**.

### 11.2. Chỉ số mảng

```java
static int choose(int[] values, boolean pickSecond) {
    int index = pickSecond ? 1 : 3;
    return values[index];
}
```

Kết quả `index ∈ {1, 3}` là một phần của bằng chứng. Để kết luận truy cập an toàn, còn cần biết `values != null` và `values.length > 3`. Tập giá trị của `index` tự nó **không chứng minh** truy cập hợp lệ. Ví dụ, với mảng hai phần tử, nhánh `index = 3` gây `ArrayIndexOutOfBoundsException`.

### 11.3. Phân tích taint và lựa chọn đường tới sink

```java
static void execute(java.sql.Statement st, String userInput, boolean safeMode)
        throws java.sql.SQLException {
    String sql;
    if (safeMode) {
        sql = "SELECT id FROM users";
    } else {
        sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    }
    st.executeQuery(sql);
}
```

Lan truyền hằng/value-set analysis có thể giúp nhận biết những giá trị cố định và nhánh khả thi. Tuy nhiên, **taint analysis** trả lời câu hỏi khác: dữ liệu không đáng tin từ `userInput` có thể đi tới điểm nhạy cảm `executeQuery` không? Ở nhánh `safeMode == false`, câu SQL được nối chuỗi với đầu vào và có nguy cơ SQL injection.

Vì vậy, **không được coi “đầu ra không phải hằng” đồng nghĩa “đầu ra nhiễm bẩn”**. Một giá trị không hằng có thể an toàn, còn một giá trị hằng có thể là cấu hình sai hoặc hardcoded secret. Các miền hằng, tập giá trị, taint và nullness thường được kết hợp, mỗi miền bảo vệ một thuộc tính riêng.

Biện pháp sửa cho giá trị đầu vào đưa vào SQL là dùng **`PreparedStatement` và tham số hóa giá trị**, đồng thời kiểm tra quyền truy cập và các trường hợp cần kiểm soát định danh SQL động.

## 12. Đọc cảnh báo phân tích Java trong IDE, build và CI

Ví dụ báo cáo giả định:

```text
Rule: possible-division-by-zero
Location: OrderCalculator.java:42
Expression: amount / divisor
Abstract values of divisor: {0, 2}
Path: branch useDefault=false -> divisor=0 -> division
Analysis: completed for module checkout
```

Để đánh giá kết quả:

1. **Đọc rule và bằng chứng:** công cụ đã chứng minh mẫu số có thể bằng 0 hay chỉ không chứng minh được khác 0? Hai kết luận khác nhau.
2. **Kiểm tra điểm hợp luồng:** giá trị 0 đến từ nhánh nào? `join` có gộp thông tin từ những đường không thể xảy ra cùng nhau không?
3. **Kiểm tra vòng lặp và tác dụng phụ:** có phép gán hoặc lời gọi làm mất hằng trước khi tới phép chia không?
4. **Xem giả định Java:** kiểu `int`/`long` hay số dấu phẩy động? Có ngoại lệ, alias, reflection, native code hoặc nguồn runtime không được mô hình hóa không?
5. **Kiểm tra phạm vi quét:** đúng commit, module, classpath, quy tắc, severity filter, baseline và trạng thái job chưa?
6. **Kiểm chứng rồi sửa nguyên nhân:** dùng test đại diện cho nhánh nghi ngờ, sửa guard hoặc hợp đồng đầu vào, chạy lại phân tích.

Hai lỗi diễn giải cần tránh:

- **False positive:** miền trừu tượng quá rộng nên cho phép một giá trị/đường đi không thể xảy ra trong chương trình thực.
- **False negative:** thiếu mã được quét, thiếu mô hình thư viện, cắt bỏ đường do giả định sai, hoặc rule không hỗ trợ dạng lỗi thực tế.

Thông báo **“0 cảnh báo”** chỉ có nghĩa chưa có finding được báo cáo trong **phạm vi, cấu hình và giả định** của lần phân tích hoàn tất; nó không chứng minh mọi giá trị thực thi đã được xét chính xác.

## 13. Thực hành: tự tính hằng và tập giá trị

Xét đoạn Java:

```java
static int total(boolean vip, boolean rush) {
    int base = 40;
    int bonus;

    if (vip) {
        bonus = 5;
    } else {
        bonus = 10;
    }

    int amount = base + bonus;
    if (rush) {
        amount += 2;
    }
    return amount;
}
```

**Câu hỏi:**

1. Sau câu lệnh `base = 40`, miền lan truyền hằng lưu gì?
2. Ngay sau `if (vip)`, miền hằng cho `bonus` là gì? Miền tập giá trị cho `bonus` là gì?
3. Trước `if (rush)`, giá trị của `amount` có thể là những gì?
4. Sau điểm hợp `if (rush)`, tập giá trị trả về có thể là gì? Lan truyền hằng cơ bản kết luận thế nào?
5. Nếu analyzer chỉ biết khoảng `[45, 52]`, nó có thể báo khả năng `amount == 48` dù giá trị đó có thật không?
6. Giả sử có ràng buộc `rush == vip`, việc hợp các tập độc lập có tạo giá trị dư không?

**Đáp án và giải thích:**

1. `base = CONST(40)`.
2. `bonus = UNKNOWN` trong miền hằng; `bonus ∈ {5, 10}` trong miền tập giá trị.
3. `amount ∈ {45, 50}`.
4. Nếu `rush == false`, giá trị là `{45, 50}`; nếu `rush == true`, giá trị là `{47, 52}`. Tổng hợp: **`{45, 47, 50, 52}`**. Miền hằng cơ bản ghi `UNKNOWN`.
5. Có. Khoảng `[45, 52]` chứa 48 nhưng tập chính xác ở câu 4 không chứa 48; đây là khả năng dư do trừu tượng hóa.
6. Có. Với `rush == vip`, chỉ hai tổ hợp xảy ra: `vip=true, rush=true → 47` và `vip=false, rush=false → 50`. Tập chính xác là **`{47, 50}`**, nhỏ hơn tập ở câu 4.

### Bài tập mở rộng về vòng lặp

```java
static int repeat() {
    int x = 0;
    for (int i = 0; i < 2; i++) {
        x += 3;
    }
    return x;
}
```

Hãy vẽ CFG với các điểm **khởi tạo → điều kiện → thân → cập nhật → điều kiện → thoát**, rồi ghi tập giá trị của `x` ở **header** sau khi đã xét mọi lượt: `{0, 3, 6}`. Nếu lọc nhánh `i >= 2` đúng và giữ quan hệ giữa `i` với `x`, có thể chứng minh kết quả trả về là **6**. Miền hằng cơ bản hợp nhiều giá trị tại header có thể mất thông tin đó. Đây là một ví dụ cho thấy **mức chính xác của miền và điều kiện đường đi** quyết định kết luận.

## 14. Ghi nhớ

- **Lan truyền hằng** xác nhận một giá trị duy nhất tại điểm chương trình; **tập giá trị có thể xuất hiện** giữ nhiều khả năng, ví dụ `{2, 8}`.
- Miền hằng có `⊥` (không tới được), `CONST(c)` (chắc chắn bằng `c`) và `⊤` (không xác định được một hằng); phép `join` hợp thông tin từ các đường đi.
- CFG và **hàm truyền** quyết định trạng thái trước/sau lệnh; **worklist** lặp qua vòng lặp đến **điểm cố định**.
- Tập giá trị, khoảng giá trị, nullness, taint và các miền quan hệ giữ những loại thông tin khác nhau; chọn miền theo câu hỏi kiểm tra và giới hạn chi phí.
- Để tránh kết luận sai trên Java, cần xét **tràn `int`, ngoại lệ, alias/heap, lời gọi liên thủ tục, thư viện và cấu hình runtime**.
- Khi đọc cảnh báo tại IDE/build/CI, kiểm tra **giá trị có thể xảy ra, đường đi, phạm vi và giả định của analyzer**; một cảnh báo có thể là false positive, còn không thấy cảnh báo không chứng minh không có lỗi.
