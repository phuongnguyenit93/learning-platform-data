# Trừu tượng hóa giá trị bằng dấu: âm, không, dương

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, phân tích tĩnh mã nguồn và bytecode Java dùng các biểu diễn như đồ thị luồng điều khiển (CFG), luồng dữ liệu và **diễn giải trừu tượng** (*abstract interpretation*) để suy luận về lỗi, nguy cơ bảo mật và hành vi chương trình. Công cụ không thể liệt kê mọi giá trị của mọi biến trong mọi lần chạy. Một giải pháp là chỉ giữ những thuộc tính cần thiết cho câu hỏi đang kiểm tra.

Ví dụ, khi muốn biết một mẫu số **có thể bằng 0 hay không**, ta thường không cần biết nó là `-25`, `0` hay `371`; chỉ cần phân biệt **âm (negative)**, **bằng không (zero)** và **dương (positive)**. Cách phân tích này gọi là **trừu tượng hóa giá trị bằng dấu** (*sign abstraction* hoặc *sign analysis*).

Trong chương **Diễn giải trừu tượng**, bài học này xây dựng miền dấu, các phép hợp/lọc trạng thái, quy tắc truyền thông tin qua phép toán và điều kiện, thuật toán trên CFG cùng những giới hạn cụ thể khi áp dụng cho Java `int`/`long`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn tập giá trị nguyên bằng các dấu `-`, `0`, `+` và các tổ hợp của chúng.
2. Giải thích **miền cụ thể**, **miền trừu tượng**, hàm **trừu tượng hóa** `α`, hàm **cụ thể hóa** `γ`, quan hệ thứ tự và phép `join`.
3. Lan truyền dấu qua phép gán, nhánh `if`, điểm hợp CFG và vòng lặp đến điểm cố định.
4. Dùng miền dấu để loại nhánh không thể chạy hoặc xác định khi nào mẫu số có thể bằng 0.
5. Nhận diện những phép suy luận dấu **không an toàn với tràn số nguyên Java**, phép chia, alias hoặc dữ liệu ngoài phạm vi.
6. Đánh giá cảnh báo từ công cụ phân tích Java trong IDE, build và CI, bao gồm khả năng *false positive* và *false negative*.

## 2. Vì sao chỉ giữ dấu lại hữu ích?

Xét phương thức:

```java
static String describe(int balance) {
    if (balance < 0) {
        return "debt";
    }
    if (balance == 0) {
        return "settled";
    }
    return "credit";
}
```

Để suy luận đường trả về, analyzer không cần biết chính xác `balance = -900` hay `balance = -1`. Các giá trị âm sẽ đi cùng một nhánh; giá trị `0` đi nhánh thứ hai; các giá trị dương đi nhánh cuối.

Ta định nghĩa hàm dấu cho số nguyên:

```text
sign(x) = -   nếu x < 0
sign(x) = 0   nếu x = 0
sign(x) = +   nếu x > 0
```

Nếu đầu vào là một `int` bất kỳ, cả ba dấu ban đầu đều có thể xảy ra. Sau điều kiện `balance < 0`:

- Nhánh **true** chỉ giữ dấu `-`.
- Nhánh **false** chỉ giữ dấu `0` hoặc `+`.
- Trên nhánh false, điều kiện `balance == 0` lại tách `0` khỏi `+`.

Như vậy, phân tích dấu giúp **thu hẹp tập giá trị tại từng đường điều khiển**. Kết quả không đưa ra con số chính xác, nhưng vẫn đủ để chứng minh một số điều kiện đúng/sai.

## 3. Miền cụ thể và miền trừu tượng

### 3.1. Các giá trị cụ thể

Với kiểu `int` Java, tập giá trị cụ thể là:

```text
Int32 = {-2147483648, ..., -1, 0, 1, ..., 2147483647}
```

Khi xem những giá trị có thể đạt tới một điểm trong chương trình, ta có thể mô hình hóa trạng thái cụ thể bằng **một tập con** của `Int32`, chẳng hạn `{-2, 0, 7}`. Lưu chính xác mọi tập giá trị cho chương trình phức tạp thường quá tốn chi phí.

### 3.2. Một miền dấu có tám phần tử

Đặt tập dấu cơ sở là:

```text
Σ = {NEG, ZERO, POS}
```

Chọn miền trừu tượng là **tập tất cả tập con** của ba dấu, `A = P(Σ)`. Miền này có **8 phần tử**:

| Ký hiệu | Tập dấu | Ý nghĩa |
| --- | --- | --- |
| `⊥` | `{}` | Không có giá trị cụ thể nào đạt tới điểm đang xét |
| `NEG` | `{-}` | Chỉ giá trị âm |
| `ZERO` | `{0}` | Chỉ giá trị 0 |
| `POS` | `{+}` | Chỉ giá trị dương |
| `NONPOS` | `{-, 0}` | Không dương, `x <= 0` |
| `NONNEG` | `{0, +}` | Không âm, `x >= 0` |
| `NONZERO` | `{-, +}` | Không bằng 0 |
| `⊤` | `{-, 0, +}` | Chưa loại được dấu nào |

Các tên `NEG`, `NONPOS`, `TOP` là **ký hiệu diễn giải trong bài học**, không phải các từ khóa Java hay định dạng bắt buộc của một công cụ. Có tài liệu chỉ dùng miền hằng dấu gồm năm phần tử `⊥, -, 0, +, ⊤`; ở đây chọn **tám phần tử** vì nó biểu diễn được những điều kiện quan trọng như `x != 0` và `x >= 0`.

Không nên nhầm:

- **`⊥` — bottom:** đường hoặc trạng thái **không tới được**; không có giá trị cụ thể.
- **`⊤` — top:** giá trị có thể mang **bất cứ dấu nào**; chưa đủ thông tin.
- **`ZERO`:** giá trị chắc chắn bằng **0**; khác hoàn toàn `⊥`.

Một tham số `int x` chưa có ràng buộc khi vào phương thức thường bắt đầu tại `⊤`, **không phải `⊥`**.

### 3.3. Trừu tượng hóa và cụ thể hóa

Hàm **cụ thể hóa** `γ` ánh xạ tập dấu thành những giá trị `int` phù hợp:

```text
γ({NEG})        = mọi int < 0
γ({ZERO})       = {0}
γ({POS})        = mọi int > 0
γ({NEG, POS})   = mọi int khác 0
γ({NEG, ZERO, POS}) = Int32
γ({})           = {}
```

Hàm **trừu tượng hóa** `α` ánh xạ tập giá trị cụ thể thành những dấu hiện diện:

```text
α({-8, -1, 0, 12}) = {NEG, ZERO, POS}
α({-3, -2})        = {NEG}
α({0, 17})         = {ZERO, POS}
α({})              = {}
```

Ta quan tâm tới tính **bao phủ an toàn**: tập kết quả cụ thể có thể xảy ra phải nằm trong `γ` của kết quả trừu tượng. Cho phép **thêm khả năng** không thật sự xảy ra có thể khiến cảnh báo dư; nhưng loại nhầm khả năng có thật sẽ khiến analyzer bỏ sót lỗi.

## 4. Thứ tự thông tin, join và meet

Với miền đã chọn, dùng quan hệ thứ tự **bao hàm tập hợp**:

```text
a ⊑ b   khi và chỉ khi   a ⊆ b
```

Ví dụ `{POS} ⊑ {ZERO, POS} ⊑ {NEG, ZERO, POS}`. Vế phải càng lớn thì mô tả **càng nhiều khả năng** và thường **ít chính xác hơn**.

### 4.1. Join khi hai luồng hợp lại

Phép **join** (`⊔`) là hợp tập dấu:

```text
a ⊔ b = a ∪ b
```

| Hai trạng thái tới cùng một điểm | Join | Ý nghĩa |
| --- | --- | --- |
| `NEG`, `NEG` | `NEG` | Cả hai đường đều âm |
| `NEG`, `ZERO` | `NONPOS` | Có thể âm hoặc bằng 0 |
| `ZERO`, `POS` | `NONNEG` | Không thể âm |
| `NEG`, `POS` | `NONZERO` | Không thể bằng 0 |
| `NONZERO`, `ZERO` | `⊤` | Có thể mang cả ba dấu |
| `⊥`, `POS` | `POS` | Đường không tới được không thêm khả năng |

Lỗi thường gặp là **chọn trạng thái của một nhánh** thay vì hợp cả hai. Chẳng hạn, nếu một nhánh gán `x = -3`, nhánh còn lại gán `x = 4`, thì tại điểm hợp `x ∈ {NEG, POS}`. Kết luận `x > 0` luôn đúng sẽ không an toàn.

### 4.2. Meet khi lọc bằng điều kiện

Phép **meet** (`⊓`) của miền này là giao tập dấu:

```text
a ⊓ b = a ∩ b
```

Ví dụ, biết `x ∈ NONZERO` rồi đi vào nhánh `x > 0` thì:

```text
{NEG, POS} ∩ {POS} = {POS}
```

Nếu `x ∈ NONPOS` mà đi vào nhánh `x > 0`:

```text
{NEG, ZERO} ∩ {POS} = {} = ⊥
```

Nhánh đó **không khả thi trong mô hình**, vì không còn giá trị nào thỏa cả hai thông tin. Đối với điều kiện phức tạp, toán hạng liên quan với nhau và tác dụng phụ, việc thu hẹp có thể đòi phép phân tích mạnh hơn một phép giao đơn giản.

### 4.3. Sơ đồ thứ tự của miền dấu

```mermaid
flowchart BT
    BOT["⊥ = {}"]
    N["{NEG}"]
    Z["{ZERO}"]
    P["{POS}"]
    NZ["{NEG, ZERO}"]
    NP["{NEG, POS}"]
    ZP["{ZERO, POS}"]
    TOP["⊤ = {NEG, ZERO, POS}"]
    BOT --> N
    BOT --> Z
    BOT --> P
    N --> NZ
    N --> NP
    Z --> NZ
    Z --> ZP
    P --> NP
    P --> ZP
    NZ --> TOP
    NP --> TOP
    ZP --> TOP
```

Mũi tên chỉ quan hệ từ **ít khả năng hơn** tới **nhiều khả năng hơn**, không phải luồng điều khiển thực thi của chương trình.

## 5. Hàm truyền: phép gán và tính toán

Một trạng thái trừu tượng tại điểm chương trình có thể ghi:

```text
σ = { x -> NONZERO, y -> ZERO, z -> ⊤ }
```

Hàm truyền (`transfer function`) tính trạng thái sau lệnh từ trạng thái trước:

```text
OUT = transfer(statement, IN)
```

Ví dụ những phép suy luận **luôn đúng với Java `int`** trong luồng thực thi bình thường:

| Java | Giả định trước lệnh | Kết luận sau lệnh |
| --- | --- | --- |
| `int x = 0;` | Bất kỳ | `x = ZERO` |
| `int x = -7;` | Bất kỳ | `x = NEG` |
| `int x = 14;` | Bất kỳ | `x = POS` |
| `y = x;` | `x = NONZERO` | `y = NONZERO` |
| `y = x + 0;` | `x = NONPOS` | `y = NONPOS` |
| `y = x * 0;` | `x` là một `int` | `y = ZERO` sau khi phép tính hoàn tất |
| `y = x - x;` | Hai phép đọc cùng một local `int`, không bị thay đổi giữa chừng | `y = ZERO`, nếu analyzer nhận diện quan hệ |
| `y = -x;` | `x = POS` | `y = NEG` |

Trong quy tắc `x - x`, nếu analyzer chỉ áp dụng phép trừ của **hai dấu độc lập**, nó có thể trả kết quả rộng hơn `ZERO`. Việc nhận diện cùng một giá trị ở hai toán hạng là một khả năng tăng độ chính xác, **không mặc nhiên có ở mọi công cụ**.

### 5.1. Bảng dấu cho phép nhân nếu không tràn số

Trên số nguyên toán học, hoặc với phép toán Java mà ta **đã chứng minh không tràn**, phép nhân có bảng:

| `×` | `NEG` | `ZERO` | `POS` |
| --- | --- | --- | --- |
| **`NEG`** | `POS` | `ZERO` | `NEG` |
| **`ZERO`** | `ZERO` | `ZERO` | `ZERO` |
| **`POS`** | `NEG` | `ZERO` | `POS` |

Với tập dấu nhiều phần tử, ta áp dụng phép toán cho từng cặp dấu và hợp kết quả. Ví dụ khi không tràn:

```text
NONPOS × POS
= ({NEG, ZERO} × {POS})
= {NEG, ZERO}
= NONPOS
```

**Bảng trên không an toàn để dùng nguyên xi cho mọi phép nhân Java `int`/`long`.** Tràn số có thể làm đổi dấu hoặc cho kết quả bằng 0 dù hai toán hạng đều khác 0. Mục 6 phân tích giới hạn này.

### 5.2. Phép cộng cần cân nhắc cả dấu và độ lớn

Nếu làm việc trên số nguyên toán học, không có overflow:

- `POS + POS → POS`.
- `NEG + NEG → NEG`.
- `ZERO + s → s`.
- `POS + NEG → {NEG, ZERO, POS}`, vì không biết độ lớn tương đối.

Ví dụ `5 + (-2) = 3`, `5 + (-5) = 0`, `5 + (-8) = -3`. Chỉ biết **dấu** không đủ phân biệt ba trường hợp.

Khi dùng `int` Java, tràn số còn làm các quy tắc “cùng dấu giữ dấu” không luôn đúng. Do đó, một analyzer tuân thủ ngữ nghĩa Java phải **mở rộng tập kết quả** hoặc kết hợp thêm miền giá trị để chứng minh không tràn trước khi kết luận.

## 6. Ngữ nghĩa Java: tràn số, chia nguyên và Math.abs

Đây là ranh giới quan trọng giữa ví dụ dấu trên số học toán học và phân tích mã Java thực tế.

### 6.1. Tràn số nguyên có thể đảo dấu

```java
int a = Integer.MAX_VALUE; // dương
int b = a + 1;             // Integer.MIN_VALUE: âm

int c = 65_536;            // dương
int d = c * c;             // 0 trong int 32 bit
```

Vì vậy:

- **`POS + POS` không luôn là `POS`** với `int`; có thể ra số âm.
- **`POS * POS` không luôn là `POS`**; ví dụ trên cho kết quả `ZERO`, và các giá trị khác có thể cho `NEG`.
- Các phép tính trên `long` cũng phải xét tràn số 64 bit.

Nếu không có thông tin về độ lớn, một hàm truyền đơn giản nhưng **an toàn** có thể trả `⊤` cho các phép `+` hoặc `*` có nguy cơ tràn. Cách này có thể bỏ mất độ chính xác nhưng không loại nhầm dấu thực tế. Công cụ chính xác hơn có thể kết hợp **interval analysis**, kiểm tra overflow hoặc giá trị hằng để thu hẹp kết quả.

Ngược lại, `x + 0` luôn giữ nguyên giá trị `int` và `x * 0` luôn bằng 0 sau khi tính toán; không cần mất thông tin trong những trường hợp này.

### 6.2. Phép đổi dấu cũng có ngoại lệ

```java
int min = Integer.MIN_VALUE; // -2147483648
int negated = -min;          // vẫn là Integer.MIN_VALUE
int absolute = Math.abs(min); // vẫn âm
```

Vì `-Integer.MIN_VALUE` không biểu diễn được dưới dạng `int` dương, phép đổi dấu tràn và kết quả vẫn âm. Do đó:

- `-POS → NEG` an toàn cho `int`.
- `-ZERO → ZERO` an toàn.
- `-NEG` phải cho phép **`POS` hoặc `NEG`** nếu chưa loại trừ `Integer.MIN_VALUE`.
- `Math.abs(x)` **không được coi là luôn `NONNEG`** với `int`/`long` bất kỳ.

Một công cụ cảnh báo khả năng `Math.abs(Integer.MIN_VALUE) < 0` không nhất thiết đang báo nhầm; đây là đặc điểm cần mô hình hóa đúng theo Java.

### 6.3. Chia nguyên: kết quả có thể bằng 0 dù hai toán hạng khác 0

```java
int x = 1;
int y = 2;
int z = x / y; // z = 0
```

Java `int` chia lấy phần nguyên hướng về 0. Vì vậy `POS / POS` có thể thuộc `{ZERO, POS}` và `NEG / POS` có thể thuộc `{NEG, ZERO}` **khi mẫu số khác 0**. Trường hợp `Integer.MIN_VALUE / -1` cho `Integer.MIN_VALUE`, không tạo ra số dương như phép chia trên số nguyên toán học.

Nếu mẫu số có thể bằng 0, analyzer cần xét **đường ném `ArithmeticException`**. Không được gán một dấu cho kết quả ở đường chia cho 0 rồi tiếp tục như thể có phép chia thành công.

**Phạm vi:** Các quy tắc dấu ở đây dành cho kiểu nguyên. Với `float`/`double`, còn có `NaN`, vô cực và **`-0.0`**; muốn phân tích an toàn cần miền và quy tắc riêng, không dùng trực tiếp miền ba dấu cho số nguyên.

## 7. Lọc dấu theo điều kiện if

Giả sử trước một điều kiện, analyzer biết `x = ⊤` (cả ba dấu khả dĩ). Với biểu thức so sánh **trực tiếp một `int` và 0**, ta có thể lọc:

| Điều kiện | Nhánh true | Nhánh false |
| --- | --- | --- |
| `x < 0` | `NEG` | `NONNEG` |
| `x <= 0` | `NONPOS` | `POS` |
| `x == 0` | `ZERO` | `NONZERO` |
| `x != 0` | `NONZERO` | `ZERO` |
| `x > 0` | `POS` | `NONPOS` |
| `x >= 0` | `NONNEG` | `NEG` |

Nếu đã biết `x = NONZERO`, việc rẽ nhánh `x < 0` là giao với tập dấu tương ứng:

```text
true  : {NEG, POS} ∩ {NEG}       = {NEG}
false : {NEG, POS} ∩ {ZERO, POS} = {POS}
```

Trên mỗi nhánh, thông tin về `x` chính xác hơn. Đây là **lọc theo cạnh** (*edge refinement*) hoặc **phân tích nhạy theo đường đi** ở mức điều kiện đơn giản.

Khi điều kiện có biểu thức phức tạp như `x + 1 > 0`, cần xét overflow; không thể chuyển máy móc thành `x >= 0` với mọi Java `int`.

## 8. Ví dụ đầy đủ: lan truyền dấu qua CFG

Xét phương thức:

```java
static int nonNegative(int amount) {
    int result;

    if (amount > 0) {
        result = amount;
    } else {
        result = 0;
    }

    if (result < 0) {
        throw new IllegalStateException("unreachable");
    }
    return result;
}
```

Đầu vào `amount` là một `int` bất kỳ, ban đầu `amount = ⊤`.

```mermaid
flowchart TD
    E["Entry: amount = TOP"] --> C{"amount > 0?"}
    C -->|true: amount = POS| T["result = POS"]
    C -->|false: amount = NONPOS| F["result = ZERO"]
    T --> J["Join: result = NONNEG"]
    F --> J
    J --> G{"result < 0?"}
    G -->|"true: NONNEG ∩ NEG = ⊥"| U["Nhánh không tới được"]
    G -->|"false"| R["return result"]
```

Đọc từng bước:

1. **Entry:** `amount = {NEG, ZERO, POS}`.
2. **Nhánh `amount > 0`:** chỉ còn `POS`. Vì `result = amount`, `result = POS`.
3. **Nhánh `amount <= 0`:** `amount = NONPOS`, nhưng `result` được gán hằng 0 nên `result = ZERO`.
4. **Join:** `POS ⊔ ZERO = NONNEG`.
5. **Điều kiện `result < 0`:** `NONNEG ⊓ NEG = ⊥`, nên đường tới `throw` **không thể xảy ra** theo mô hình.
6. **Return:** `result` thuộc `NONNEG`, nghĩa là trả về 0 hoặc số dương.

Điều đáng chú ý: analyzer **không cần biết giá trị chính xác** của `amount`; thông tin dấu đã đủ chứng minh nhánh ném ngoại lệ không tới được.

### 8.1. Thay đổi nhỏ làm kết luận khác đi

Nếu thay `result = amount;` bằng:

```java
result = amount + 1;
```

thì suy luận `POS + POS → POS` theo số học toán học có thể **sai với Java `int`**: khi `amount = Integer.MAX_VALUE`, `amount + 1` âm. Một analyzer bảo thủ phải cho phép dấu âm ở kết quả nếu không có bằng chứng về giới hạn giá trị.

Như vậy, kết luận nhánh `throw` không tới được trong ví dụ ban đầu dựa trên **phép gán trực tiếp**, không phụ thuộc vào quy tắc cộng thiếu kiểm tra overflow.

## 9. Vòng lặp và tính đến điểm cố định

Một vòng lặp tạo **cạnh quay lại** (*back edge*) trên CFG. Trạng thái ở header phải hợp cả giá trị từ trước vòng lặp và giá trị từ các lượt lặp trước.

```java
static int marker(boolean repeat) {
    int state = 0;
    while (repeat && state == 0) {
        state = 1;
    }
    return state;
}
```

Không cần biết `repeat` là true hay false để suy ra kết quả `state` **chỉ bằng 0 hoặc dương**.

Một phép phân tích tiến (*forward analysis*) có thể tính như sau:

| Giai đoạn | Trạng thái `state` ở header | Lý do |
| --- | --- | --- |
| Trước vòng lặp | `ZERO` | `state = 0` |
| Sau khi xét thân một lần | `ZERO ⊔ POS = NONNEG` | Thân đặt `state = 1` rồi quay lại header |
| Lượt phân tích kế | `NONNEG` | Hợp thêm `POS` không làm thay đổi |
| Sau vòng lặp | `NONNEG` (bảo thủ) | Có thể không vào thân, hoặc vào một lần |

Kết quả `NONNEG` đã là **điểm cố định** đối với thông tin dấu tại header: phân tích lại không tạo dấu mới. Thực tế, với đoạn mã này có thể chứng minh kết quả chỉ thuộc `{0,1}`, nhưng miền dấu không giữ độ lớn cụ thể.

### 9.1. Phương trình luồng dữ liệu

Với một block `B` trên CFG:

```text
IN[B]  = JOIN(OUT[P] với mọi tiền nhiệm P có thể tới B)
OUT[B] = transfer_B(IN[B])
```

Nếu phân tích lọc theo điều kiện tại mỗi cạnh, phương trình `IN[B]` sẽ hợp **trạng thái sau khi đã lọc của các cạnh đi vào**.

Một thuật toán worklist đơn giản:

```text
Khởi tạo tham số ở entry theo giả định đã biết (mặc định TOP).
Khởi tạo các block chưa tới được là BOTTOM.
Đưa entry vào worklist.

while worklist chưa rỗng:
    B = lấy một block
    tính trạng thái IN[B] từ các cạnh tiền nhiệm
    tính trạng thái OUT[B] bằng hàm truyền
    nếu OUT[B] thay đổi:
        cập nhật OUT[B]
        đưa các block kế tiếp cần xét vào worklist

Kết thúc khi không còn trạng thái thay đổi.
```

Với miền tập con của ba dấu, chuỗi tăng nghiêm ngặt tối đa chỉ dài vài bước, nên các phép truyền **đơn điệu** trên miền hữu hạn cho phép thuật toán hội tụ mà không cần widening. Điều này khác với miền khoảng không bị giới hạn, nơi thuật toán có thể cần **widening** để bảo đảm dừng.

### 9.2. Bất biến vòng lặp từ thông tin dấu

Trong ví dụ `marker`, `state = NONNEG` ở header là một **bất biến trừu tượng**: mọi trạng thái cụ thể có thể tới header đều được bao phủ bởi `ZERO` hoặc `POS`.

Bất biến như vậy giúp loại nhánh `state < 0`. Tuy nhiên, nó **không chứng minh** vòng lặp chắc chắn kết thúc trong mọi chương trình nói chung; chứng minh dừng đòi thông tin về điều kiện, tiến triển, lời gọi và tác dụng phụ. Trong ví dụ cụ thể, có thể lập luận trực tiếp rằng thân đặt `state = 1` nên điều kiện `state == 0` sai ở lần kiểm tra kế tiếp, nếu không có tác dụng khác thay đổi `state`.

## 10. Ứng dụng: chia cho 0 và kiểm tra đường đi

### 10.1. Mẫu số chưa được kiểm tra

```java
static int divide(int numerator, int denominator) {
    return numerator / denominator;
}
```

Ban đầu `denominator = ⊤`, trong đó có `ZERO`. Phân tích dấu có thể báo **nguy cơ chia cho 0**; nó không khẳng định mọi lần gọi đều lỗi. Đường có `denominator == 0` ném `ArithmeticException`.

### 10.2. Điều kiện loại trừ số 0

```java
static int divideSafely(int numerator, int denominator) {
    if (denominator == 0) {
        return 0;
    }
    return numerator / denominator;
}
```

Sau nhánh `denominator == 0` đã `return`, đường tới phép chia chỉ còn `denominator = NONZERO`. Với `int` Java, mẫu số khác 0 loại bỏ lỗi `ArithmeticException` do chia cho 0; phép chia vẫn có quy tắc tràn đặc biệt ở `Integer.MIN_VALUE / -1`, nhưng Java trả về `Integer.MIN_VALUE` cho trường hợp đó.

**Cần phân biệt**:

- **`denominator ∈ NONZERO`**: chứng minh không bằng 0 trong mô hình và giả định hiện tại.
- **`denominator ∈ ⊤`**: có thể bằng 0; chưa chứng minh an toàn.
- **`denominator ∈ ZERO`**: chắc chắn bằng 0 trên đường đang xét; lệnh chia nguyên sẽ ném ngoại lệ nếu được thực hiện.

### 10.3. Biết không âm vẫn chưa đủ kiểm tra chỉ số mảng

```java
static int read(int[] values, int index) {
    if (index < 0) {
        return -1;
    }
    return values[index];
}
```

Ở dòng `values[index]`, miền dấu cho biết `index = NONNEG`. Nhưng `index` vẫn có thể **lớn hơn hoặc bằng `values.length`**, và `values` có thể bằng `null`. Phân tích dấu chỉ trả lời bài toán về **dấu**, chưa đủ chứng minh truy cập mảng an toàn; cần thêm miền khoảng/quan hệ và thông tin nullness.

## 11. Giới hạn: độ chính xác và nguồn cảnh báo sai

### 11.1. Dấu không giữ độ lớn

Hai giá trị `1` và `2_000_000` đều là `POS`, dù ý nghĩa khi so sánh ngưỡng hoặc nhân với số khác rất khác. Với `x ∈ POS`, biểu thức `x > 100` có thể đúng hoặc sai; miền dấu không thể kết luận một nhánh chắc chắn.

### 11.2. Dấu không giữ quan hệ giữa hai biến

```java
static int cancel(int x) {
    int y = x;
    return x - y;
}
```

Kết quả luôn bằng 0. Nhưng nếu analyzer chỉ lưu dấu của `x` và `y` **độc lập**, phép trừ hai giá trị `⊤` có thể cho `⊤`. Cần nhận diện phép gán, quan hệ bằng nhau hoặc phương pháp phân tích tương quan để kết luận `ZERO`.

Nguyên tắc tương tự áp dụng cho các cặp giá trị từ hai nhánh cùng phụ thuộc một điều kiện: hợp thông tin riêng từng biến có thể sinh những tổ hợp không thể xảy ra, tạo *false positive*.

### 11.3. Heap, alias và lời gọi phương thức

```java
final class Counter {
    int value;
}

static int readAfterChange(Counter a, Counter b) {
    a.value = 0;
    return b.value;
}
```

Nếu `a == b`, giá trị trả về bằng 0. Nếu `a != b`, ta chưa biết dấu của `b.value` nếu không có thông tin khác. Phân tích trên field cần mô hình **alias/points-to**, trạng thái heap và tác dụng phụ của lời gọi.

Với dependency injection, reflection, native code, thư viện chưa được mô hình hóa hoặc thông tin classpath không đầy đủ, công cụ có thể không biết lời gọi thay đổi giá trị thế nào. Để giữ tính bao phủ an toàn, analyzer cần **mở rộng trạng thái** khi giá trị có thể đã thay đổi, thay vì giữ nhầm dấu cũ.

### 11.4. Ngoại lệ và sự kiện đồng thời

Nếu một biểu thức ném ngoại lệ, đường đi bình thường tới câu lệnh sau đó không còn. CFG của Java cần tính đến cạnh ngoại lệ liên quan. Với biến chia sẻ giữa các luồng, thông tin dấu còn phụ thuộc tính nhìn thấy bộ nhớ và đồng bộ; suy luận chỉ từ một luồng có thể không đủ để khẳng định bất biến toàn chương trình.

### 11.5. False positive và false negative

| Trường hợp | Cơ chế | Hướng kiểm chứng |
| --- | --- | --- |
| **False positive** | Miền dấu `⊤` còn chứa `ZERO` dù ràng buộc khác loại trừ 0 | Kiểm tra guard, giá trị hằng, miền khoảng và quan hệ biến |
| **False positive** | Hai nhánh không thể xảy ra cùng nhau bị hợp khiến xuất hiện tổ hợp giả | Kiểm tra điều kiện đường đi và phụ thuộc giữa biến |
| **False negative** | Hàm truyền dùng bảng dấu số học toán học nhưng bỏ qua overflow Java | Kiểm tra `int`/`long`, `Math.abs`, chia nguyên và giá trị biên |
| **False negative** | Phân tích thiếu module, đường ngoại lệ hoặc tác dụng phụ qua lời gọi động | Kiểm tra coverage, bytecode, classpath và mô hình thư viện |
| **Không xác định đầy đủ** | Rule bị tắt, báo cáo bị lọc, job bị skip hoặc lỗi | Kiểm tra trạng thái scan và cấu hình trước khi kết luận |

**Một kết quả 0 cảnh báo không phải bằng chứng chương trình không có lỗi.** Nó chỉ nói rằng công cụ không báo finding theo những rule, phạm vi và giả định được áp dụng trong lần phân tích hoàn tất.

## 12. So sánh miền dấu với các miền trừu tượng khác

| Miền | Biểu diễn ví dụ | Câu hỏi trả lời tốt | Điều không suy ra được |
| --- | --- | --- | --- |
| **Dấu** | `NEG`, `ZERO`, `NONZERO` | Có thể bằng 0? Có thể âm? | Chính xác bằng bao nhiêu? Có vượt độ dài mảng? |
| **Lan truyền hằng** | `CONST(7)`, `UNKNOWN` | Chắc chắn bằng một giá trị? | Khi biến thuộc `{3,7}`, không biểu diễn được cả hai |
| **Tập giá trị hữu hạn** | `{0, 2, 5}` | Những giá trị rời rạc nào khả dĩ? | Khó giữ tập lớn hoặc vô hạn |
| **Khoảng** | `[-10, 20]` | Cận dưới/trên và điều kiện ngưỡng | Các “lỗ” giữa những giá trị |
| **Nullness** | `NULL`, `NONNULL`, `MAYBE_NULL` | Tham chiếu có thể null? | Giá trị số và quan hệ số học |
| **Taint** | `TAINTED`, `CLEAN` | Dữ liệu không tin cậy có tới sink? | Một biến nhiễm bẩn có âm/dương không |
| **Miền quan hệ** | `x < y`, `x == y` | Ràng buộc giữa nhiều biến | Có thể tốn tài nguyên phân tích hơn |

Các miền có thể được **kết hợp**. Ví dụ: để chứng minh phép chia an toàn, miền dấu có thể đủ nếu chứng minh mẫu số thuộc `NONZERO`; để chứng minh một vòng lặp đếm không vượt cận mảng, cần thêm khoảng hoặc quan hệ giữa chỉ số và độ dài.

## 13. Đọc một cảnh báo thực tế trong IDE, build và CI

Giả sử công cụ phân tích Java đưa ra báo cáo minh họa:

```text
Rule: possible-division-by-zero
File: BillingService.java
Expression: amount / rate
Abstract state at call site: rate = {NEG, ZERO, POS}
Finding: denominator may be zero
Analysis: completed; module=checkout
```

Để diễn giải có căn cứ:

1. **Nhận diện rule:** Đây là cảnh báo **có thể** chia cho 0; công cụ chưa nói phép chia chắc chắn gây lỗi.
2. **Xem đường tạo giá trị:** `rate` được gán ở đâu, có guard `rate != 0` nào trước phép chia, có nhánh quay lại làm thay đổi trạng thái không?
3. **Đọc miền trừu tượng:** `{NEG, ZERO, POS}` có thể là đầu vào thực sự không bị ràng buộc hoặc là kết quả mất độ chính xác do gộp các nhánh.
4. **Kiểm tra ngữ nghĩa Java:** Phép chia dùng `int`, `long`, `float` hay `double`? Với số dấu phẩy động, chia cho 0 có ngữ nghĩa khác phép chia nguyên.
5. **Kiểm tra mô hình:** Caller, callee, classpath, bytecode, reflection, biến chia sẻ và các đường ngoại lệ có được xét đủ không?
6. **Đối chiếu thực tế:** Dùng test cho `rate = 0` và đường đi qua guard; sửa hợp đồng đầu vào hoặc logic kiểm tra nếu phát hiện đường lỗi.
7. **Xác minh pipeline:** Kiểm tra đúng commit, rule profile, suppression, baseline, số tệp được quét và trạng thái hoàn thành của job CI trước khi nói “đã sạch”.

Một cảnh báo hợp lý đôi khi cần sửa bằng điều kiện kiểm tra giá trị; khi cảnh báo là false positive, cần ghi rõ **bằng chứng về đường đi/điều kiện** và lý do suppression nếu có, thay vì tắt rule rộng rãi.

## 14. Thực hành tự kiểm tra

### Bài tập A — Ghép dấu qua hai nhánh

```java
static int choose(boolean flag) {
    int value;
    if (flag) {
        value = -8;
    } else {
        value = 5;
    }
    return value;
}
```

**Câu hỏi:**

1. Ở hai nhánh, `value` có dấu gì?
2. Ở điểm hợp ngay trước `return`, miền dấu bằng gì?
3. Có thể khẳng định `value != 0` không?

**Đáp án:** Nhánh true là `NEG`, nhánh false là `POS`. Phép join tạo `NONZERO = {NEG, POS}`. Vì cả hai nhánh đều gán giá trị khác 0 và không có phép sửa đổi sau đó, có thể khẳng định `value != 0` trong phương thức này.

### Bài tập B — Lọc điều kiện và đường không tới được

```java
static int guarded(int x) {
    if (x <= 0) {
        return 0;
    }
    if (x < 0) {
        return -1;
    }
    return x;
}
```

**Câu hỏi:** Dấu của `x` tại lần kiểm tra `x < 0` là gì? Nhánh `return -1` có thực thi không?

**Đáp án:** Nếu đã đi qua điều kiện `x <= 0` mà không `return`, thì `x = POS`. Giao `POS ⊓ NEG = ⊥`, nên nhánh `return -1` không tới được. Phương thức trả 0 khi `x <= 0`, còn khi `x > 0` thì trả `x`.

### Bài tập C — Bẫy overflow Java

```java
static int square(int x) {
    return x * x;
}
```

**Câu hỏi:** Nếu `x = POS`, có thể khẳng định kết quả `square(x)` là `POS` không? Hãy nêu một trường hợp phản ví dụ.

**Đáp án:** Không thể. Với `x = 65_536`, phép nhân `int` cho 0 do tràn: `65_536 * 65_536 == 0` theo ngữ nghĩa `int` Java. Với giá trị khác, bình phương cũng có thể mang dấu âm sau tràn. Bảng `POS × POS → POS` chỉ áp dụng khi đã loại trừ overflow.

### Bài tập D — Kiểm tra chia cho 0

```java
static int ratio(int numerator, int divisor) {
    if (divisor != 0) {
        return numerator / divisor;
    }
    return 0;
}
```

**Câu hỏi:** Ở đường `numerator / divisor`, `divisor` có miền dấu nào? Có thể loại cảnh báo chia nguyên cho 0 không?

**Đáp án:** Nhánh true của `divisor != 0` lọc `divisor` từ `⊤` thành `NONZERO`. Trong phạm vi phương thức này, nếu `divisor` không bị thay đổi giữa phép kiểm tra và phép chia, có thể loại nguy cơ chia cho 0 trên đường đó.

### Bài tập E — Điểm cố định

```java
static int marker(boolean active) {
    int mark = 0;
    while (active && mark == 0) {
        mark = 7;
    }
    return mark;
}
```

**Câu hỏi:** Tính trạng thái dấu của `mark` ở header sau khi hợp trạng thái đầu vòng và cạnh quay lại; nêu kết quả khi trạng thái ổn định.

**Đáp án:** Trạng thái đi vào là `ZERO`. Sau lượt có thân, `mark = 7` cho `POS`. Join tại header là `ZERO ⊔ POS = NONNEG`. Lần phân tích kế giữ `NONNEG`, đạt điểm cố định. Giá trị thực của `mark` trong ví dụ thuộc `{0, 7}`, nhưng miền dấu chỉ biểu diễn `{ZERO, POS}`.

## 15. Ghi nhớ

- **Miền dấu** thay tập giá trị nguyên bằng tám tổ hợp của ba dấu `NEG`, `ZERO`, `POS`, gồm `⊥` (không tới được) và `⊤` (chưa biết dấu).
- **`join` là hợp tập dấu**, dùng tại điểm hợp luồng; **`meet` là giao**, hỗ trợ lọc theo điều kiện. Đường có trạng thái rỗng `⊥` không khả thi trong mô hình.
- Phân tích đi qua **CFG**, áp dụng **hàm truyền** và lặp qua các **cạnh quay lại** đến **điểm cố định**; miền dấu hữu hạn không cần widening khi hàm truyền đơn điệu.
- **Số học Java cần mô hình overflow**: `POS + POS` và `POS * POS` không mặc nhiên `POS`; `-Integer.MIN_VALUE` và `Math.abs(Integer.MIN_VALUE)` vẫn âm.
- Miền dấu hữu ích cho câu hỏi **“có thể bằng 0/âm/dương không?”**, nhưng không đủ cho mọi điều kiện ngưỡng, giới hạn mảng, quan hệ giữa biến hay đường dữ liệu bảo mật.
- Khi kiểm tra warning trong **IDE, build và CI**, đối chiếu đường đi, rule, ngữ nghĩa Java, classpath và phạm vi phân tích trước khi xác nhận lỗi hay đánh dấu false positive.
