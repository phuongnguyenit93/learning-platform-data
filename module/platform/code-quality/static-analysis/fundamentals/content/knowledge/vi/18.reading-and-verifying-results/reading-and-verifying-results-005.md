# Lần theo điều kiện nhánh và các giả định của công cụ

## Mục tiêu học tập

Một cảnh báo phân tích tĩnh như **“Possible division by zero”**, **“Possible null dereference”** hoặc **“Untrusted input reaches SQL query”** không tự chứng minh lỗi có thể xảy ra trong chương trình thật. Ngược lại, một báo cáo không có cảnh báo cũng không chứng minh mọi đường đi đều an toàn. Người đọc kết quả phải hiểu **điều kiện nào đưa chương trình đến điểm lỗi** và **giả định nào được analyzer dùng trong lúc suy luận**.

Bài học thuộc chương **Đọc và xác minh kết quả** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung liên hệ trực tiếp với luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, symbolic execution, phân tích bytecode Java, cảnh báo lỗi/bảo mật, false positive và việc đưa công cụ vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Đọc một trace theo thứ tự **entry → nhánh → gán/đổi trạng thái → lời gọi → sink/exception**.
2. Viết **path condition** cho từng nhánh và kiểm tra điều kiện gây lỗi có khả thi hay mâu thuẫn.
3. Phân biệt **sự kiện suy ra từ mã**, **giả định do hợp đồng/mô hình cung cấp** và **trường hợp chưa đủ thông tin**.
4. Nhận ra false positive do gộp các trạng thái không còn tương quan hoặc do summary quá thô.
5. Nhận ra false negative có thể xuất hiện khi công cụ giả định sai về callee, heap, kiểu số Java hoặc phạm vi được quét.
6. Chuyển một đường lỗi nghi vấn thành đầu vào kiểm thử, lập bằng chứng triage và diễn giải kết quả đúng giới hạn của analyzer.

## 1. Trace không chỉ là một danh sách dòng mã

Khi analyzer đưa ra một cảnh báo, có thể có:

- **Vị trí báo lỗi** (*sink*): thao tác cần một điều kiện an toàn, ví dụ mẫu số khác 0 hoặc tham chiếu khác `null`.
- **Nguồn dữ liệu** (*source*): tham số, giá trị trả về từ callee, field, dữ liệu HTTP hoặc giá trị sau phép tính.
- **Các cạnh luồng điều khiển**: nhánh `true`/`false` đã được chọn, nơi `return`/`throw` loại một đường khỏi phân tích tiếp.
- **Dòng trạng thái**: những phép gán, điều kiện số học, thay đổi trên heap và alias ảnh hưởng tới sink.
- **Các giả định**: tiền điều kiện, annotation, mô hình thư viện, điểm vào, đích gọi, giới hạn khám phá.
- **Kết luận của công cụ**: có đường nghi vấn, đã chứng minh bất khả thi, chưa kết luận, hoặc phần code không được phân tích.

Một đường đi có vẻ hợp lý theo **vị trí dòng** vẫn có thể **bất khả thi** khi xét tất cả điều kiện nhánh cùng lúc. Vì vậy, đừng chỉ đọc trace từ trên xuống như một câu chuyện; hãy kiểm tra các ràng buộc và đối chiếu với ngữ nghĩa Java.

### 1.1. Khung câu hỏi khi mở một finding

| Câu hỏi | Bằng chứng cần tìm | Sai lầm cần tránh |
| --- | --- | --- |
| Lỗi được báo ở đâu? | Rule ID, method, bytecode/source location, sink | Sửa dòng báo mà bỏ nguyên nhân từ nguồn |
| Giá trị nguy hiểm đến từ đâu? | Assignment, parameter, field, return value | Coi biến tại sink như một hằng độc lập |
| Phải đi qua những nhánh nào? | `if`, `switch`, vòng lặp, `return`, `throw` | Ghép các nhánh không thể cùng xảy ra |
| Tại sink cần thuộc tính gì? | `denominator != 0`, `ref != null`, index hợp lệ | Nhầm “có thể nguy hiểm” với “chắc chắn lỗi” |
| Tool đã giả định gì? | Summary, annotation, call graph, Java model | Coi giả định như sự thật đã kiểm chứng |
| Có một phản ví dụ thực không? | Đầu vào + đường đi + trạng thái có thể tái hiện | Dựa vào một lần chạy không lỗi để phủ định mọi đường |
| Run có hoàn tất không? | Scope, timeout, classpath, suppression, report | Xem “0 findings” thành chứng nhận an toàn |

## 2. Trạng thái ký hiệu và điều kiện đường đi

Với một analyzer có suy luận ký hiệu, ta có thể mô tả một trạng thái giản lược:

```text
State = (pc, σ, PC, H, assumptions)

pc          : vị trí chương trình/CFG
σ           : ánh xạ biến sang giá trị hoặc biểu thức ký hiệu
PC          : path condition, hội các ràng buộc nhánh đã chọn
H           : mô hình heap, field, mảng và alias (nếu cần)
assumptions : hợp đồng, mô hình và các giới hạn mà analyzer đang dùng
```

**Path condition** (`PC`) là điều kiện để đường đã đi qua thực sự xảy ra. Tại một lệnh `if (C)`:

```text
Đi nhánh true:   PC' = PC ∧ C
Đi nhánh false:  PC' = PC ∧ ¬C
```

Nếu công cụ chứng minh một nhánh có `PC'` **UNSAT**, nhánh đó bất khả thi **theo ngữ nghĩa và mô hình đã dùng**. Nếu `SAT`, có nghiệm cho công thức; vẫn cần kiểm tra nghiệm có tương ứng đường thực thi thật khi heap, external calls hoặc các giả định được xấp xỉ.

### 2.1. Gán giá trị và ràng buộc phải đi cùng nhau

Ví dụ:

```java
int value = input;
if (input > 10) {
    value = input - 10;
}
if (value == 0) {
    // ...
}
```

Ta không thể chỉ biết `value == 0` ở cuối; cần biết nó được tính từ **nhánh nào**:

| Nhánh đầu | Điều kiện của nhánh | Biểu thức của `value` | Điều kiện thêm `value == 0` | Kết quả |
| --- | --- | --- | --- | --- |
| `input > 10` | `X > 10` | `X - 10` | `X - 10 == 0` | **Bất khả thi**: đòi `X=10` nhưng `X>10` |
| `input <= 10` | `X <= 10` | `X` | `X == 0` | **Khả thi**: `X=0` |

Ở ví dụ này, phép trừ `input-10` không gây vấn đề overflow cho nhánh `input>10` kiểu `int`: kết quả nằm trong khoảng `[1, Integer.MAX_VALUE-10]`. Nếu phép biến đổi có nguy cơ tràn, phải xét số học 32-bit của Java thay vì thay bằng số nguyên toán học.

## 3. Ví dụ chính: một cảnh báo thật và một cảnh báo có thể là giả

Xét lớp Java tự chứa sau:

```java
public final class BranchTraceDemo {
    private BranchTraceDemo() {}

    // Không có đường chia cho 0 trên hai nhánh.
    public static int safeRatio(boolean premium) {
        int quota;
        int reserved;

        if (premium) {
            quota = 10;
            reserved = 9;
        } else {
            quota = 6;
            reserved = 5;
        }

        return 100 / (quota - reserved);
    }

    // Có một đường chia cho 0 thực sự khả thi.
    public static int riskyRatio(int requested, boolean premium) {
        if (requested < 0) {
            return -1;
        }
        int denominator = premium ? requested : requested + 1;
        return 100 / denominator;
    }
}
```

Đầu tiên hãy phân biệt **sự thật runtime** và **đầu ra giả định của một analyzer**:

- `safeRatio`: `premium=true` cho `quota-reserved=10-9=1`; `premium=false` cho `6-5=1`. Không có đầu vào boolean thứ ba.
- `riskyRatio`: `requested=0` và `premium=true` đi qua guard đầu, đặt `denominator=0` rồi chia cho 0, ném `ArithmeticException`.
- Một analyzer quá thô **có thể** báo sai tại `safeRatio` nếu nó quên quan hệ giữa `quota` và `reserved`. Điều này **không khẳng định một sản phẩm cụ thể sẽ báo sai**.

### 3.1. Sơ đồ đường đi

```mermaid
flowchart TD
    S(["safeRatio(premium)"]) --> SP{"premium?"}
    SP -- "true" --> ST["quota=10; reserved=9"]
    SP -- "false" --> SF["quota=6; reserved=5"]
    ST --> SD["100 / (quota-reserved) = 100 / 1"]
    SF --> SD

    R(["riskyRatio(requested,premium)"]) --> RC{"requested < 0?"}
    RC -- "true" --> RR["return -1"]
    RC -- "false: requested >= 0" --> RP{"premium?"}
    RP -- "true" --> RT["denominator=requested"]
    RP -- "false" --> RF["denominator=requested+1 (int)"]
    RT --> RE["100 / denominator"]
    RF --> RE
    RE --> RX{"denominator == 0?"}
    RX -- "yes" --> EX["ArithmeticException"]
    RX -- "no" --> OK["Normal return"]
```

Nút `denominator == 0?` trong sơ đồ là **kiểm tra do người phân tích thêm để lý giải phép chia**, không phải câu lệnh `if` có trong mã Java.

## 4. Lần theo một đường lỗi thật: `riskyRatio`

Đặt `R` là `requested` kiểu `int` và `P` là `premium` kiểu boolean. Để đi tới phép chia, đường thực thi phải **không** vào nhánh trả về sớm:

```text
PC_1 = ¬(R < 0) = (R >= 0)
```

Biểu thức ba ngôi `P ? R : R+1` tạo hai trường hợp:

| Nhánh | Điều kiện đường đi | Mẫu số tại sink | Có thể bằng 0? |
| --- | --- | --- | --- |
| `P=true` | `R >= 0 ∧ P` | `R` | **Có**, khi `R=0` |
| `P=false` | `R >= 0 ∧ ¬P` | `R+1` theo `int` | **Không** với mọi `R >= 0` kiểu `int` |

### 4.1. Dựng công thức cho đường nguy hiểm

Nhánh `premium=true`:

```text
PC_sink = (R >= 0) ∧ P
Violation = (denominator == 0) = (R == 0)

Query = (R >= 0) ∧ P ∧ (R == 0)
      = SAT

Witness: R = 0, P = true
```

Diễn giải bằng các bước Java:

```text
1. Gọi riskyRatio(0, true)
2. requested < 0 là false
3. premium là true
4. denominator = requested = 0
5. 100 / 0 -> ArithmeticException
```

Đây là một **true positive** của rule “chia cho 0” nếu cảnh báo mô tả đúng đường trên. Không cần đoán mức độ ưu tiên hay thay toàn bộ code: ta đã có **đầu vào cụ thể** và **chuỗi ràng buộc phù hợp**.

### 4.2. Chứng minh nhánh khác không chia cho 0

Nhánh `premium=false` có:

```text
PC_sink = (R >= 0) ∧ ¬P
Denominator = int32(R + 1)
Violation = (int32(R + 1) == 0)
```

Với số học nguyên 32-bit, phương trình `R+1==0` có nghiệm `R=-1` theo modulo `2^32`, nhưng nghiệm này **mâu thuẫn** với `R>=0`. Vì thế nhánh `premium=false` không chia cho 0.

**Chi tiết rất dễ nhầm:** không được kết luận `R>=0 ⇒ R+1>0` đối với Java `int`. Khi `R=Integer.MAX_VALUE`, `R+1` tràn thành `Integer.MIN_VALUE`, **âm nhưng vẫn khác 0**. Điều phải chứng minh ở sink này là **khác 0**, không phải “luôn dương”.

### 4.3. Viết bảng trạng thái trước/sau từng nhánh

| Bước | Điều kiện đã tích lũy | Giá trị liên quan | Đánh giá |
| --- | --- | --- | --- |
| Entry | `true` | `R` bất kỳ `int`; `P` bất kỳ boolean | Chưa biết |
| Qua `if (R < 0)` theo cạnh false | `R >= 0` | `R` không âm | Đường còn tới phép chia |
| Chọn `P=true` | `R >= 0 ∧ P` | `denominator = R` | Có thể 0 |
| Kiểm tra sink | `R >= 0 ∧ P ∧ R=0` | `denominator=0` | **SAT** |
| Thử nghiệm Java | `R=0, P=true` | `100/0` | Ném `ArithmeticException` |

Khi triage, bảng này thường hữu ích hơn việc chỉ ghi “variable could be zero”: nó giải thích **tại sao** có thể bằng 0 và **nhánh nào** cần được xét.

## 5. Lần theo cảnh báo giả có thể xuất hiện: `safeRatio`

`safeRatio` chứa hai cặp giá trị **có tương quan**:

```text
Nếu premium=true:   (quota,reserved)=(10,9)
Nếu premium=false:  (quota,reserved)=(6,5)
```

Ở từng nhánh:

```text
PC_true  = premium      => quota-reserved = 10-9 = 1
PC_false = ¬premium     => quota-reserved = 6-5  = 1
```

Không tồn tại đường với `quota-reserved=0`. Nếu công cụ giữ nguyên hai trạng thái cho đến sink, hoặc giữ bất biến quan hệ `quota=reserved+1`, nó có thể chứng minh phép chia an toàn.

### 5.1. Mất tương quan khi join các khoảng

Một analyzer **không quan hệ** (*non-relational*) có thể gộp các nhánh như sau:

```text
quota    ∈ [6,10]
reserved ∈ [5,9]

Phân tích khoảng độc lập:
quota - reserved ∈ [6-9, 10-5] = [-3,5]
```

Khoảng `[-3,5]` **chứa 0**. Tuy nhiên, cặp `(quota=6,reserved=6)` mà khoảng độc lập cho phép **không xuất hiện** trong chương trình thật. Một cảnh báo chỉ dựa vào khả năng 0 của khoảng là **false positive** đối với mã cụ thể này.

| Cách biểu diễn | Trạng thái analyzer giữ | Có thể tưởng tượng mẫu số 0? | Độ chính xác |
| --- | --- | --- | --- |
| Giữ từng nhánh | `(10,9)` hoặc `(6,5)` | Không | Giữ tương quan |
| Giữ quan hệ `quota-reserved=1` | Mẫu số luôn 1 | Không | Đủ cho rule |
| Khoảng độc lập | `quota∈[6,10]`, `reserved∈[5,9]` | Có, **nhưng giả** | Bảo thủ, mất thông tin |

**Không kết luận một analyzer đã join mất thông tin chỉ từ tên rule hoặc độ nghiêm trọng.** Phải xem trace, abstract state, rule implementation hoặc một thực nghiệm so sánh cấu hình khi công cụ hỗ trợ.

### 5.2. Một trace giả định cần được kiểm chứng

Giả sử báo cáo in:

```text
Rule: Possible division by zero
Method: safeRatio(boolean)
Sink: 100 / (quota - reserved)
quota ∈ [6,10]
reserved ∈ [5,9]
possible denominator = 0
```

Đây là **ví dụ tự xây**, không phải định dạng báo cáo của bất cứ sản phẩm cụ thể nào.

Người review nên hỏi:

1. Trace có chỉ được **một nhánh cụ thể** sinh ra `quota=reserved` không?
2. Nếu nói `quota=6` và `reserved=6`, giá trị `reserved=6` được gán ở đâu?
3. Ràng buộc `premium` có bị bỏ khi hai nhánh hội tụ không?
4. Có cách chứng minh invariant `quota-reserved=1` trên **tất cả** đường không?
5. Có phương thức nào sửa `quota` hoặc `reserved` sau nhánh không? Trong code hiện tại, **không có**.

Sau khi kiểm tra cả hai đường, ta kết luận không có đường chia cho 0. Nhưng nếu cùng công thức nằm trên **heap có thể bị luồng khác sửa**, hoặc có lời gọi với side effect giữa phép gán và phép chia, cần xem lại giả định; không được chuyển nguyên kết luận của local primitives sang mọi tình huống.

## 6. Bảng chân trị và ngắn mạch: nhánh nào thực sự chạy?

Trong Java, `&&` và `||` đánh giá từ trái sang phải và **ngắn mạch**. Trình phân tích phải giữ điều kiện của toán hạng trước khi quyết định có kiểm tra toán hạng sau không.

```java
static boolean safelyHasText(String text) {
    return text != null && !text.isBlank();
}

static boolean unsafeHasText(String text) {
    return text != null || !text.isBlank();
}
```

| Trường hợp | `text != null` | Với `&&` | Với `||` |
| --- | --- | --- | --- |
| `text == null` | `false` | Vế phải **không chạy** → `false` | Vế phải **chạy** → NPE |
| `text == ""` | `true` | `isBlank()` chạy → kết quả `false` | Vế phải **không chạy** → `true` |
| `text == "ok"` | `true` | `isBlank()` chạy → kết quả `true` | Vế phải **không chạy** → `true` |

Giả định ở đây là Java 11+ để có `String.isBlank()`.

Đường null dereference của `unsafeHasText` có công thức:

```text
PC = (text == null)              // vế trái của || là false
Sink = text.isBlank()            // vế phải bắt buộc đánh giá
Violation = (text == null)
PC ∧ Violation = SAT
```

Ngược lại, ở `safelyHasText`, để chạy `text.isBlank()` bắt buộc `text!=null`. Trường hợp null **không tới sink**, dù biểu thức `isBlank` nằm trên cùng một dòng Java.

### 6.1. Guard sau sink không bảo vệ được sink trước nó

```java
static int wrongOrder(String value) {
    if (value.length() > 0 && value != null) {
        return 1;
    }
    return 0;
}
```

Khi `value==null`, lời gọi `length` được thực hiện **trước** phần `value != null`. Một trace chỉ đánh dấu rằng “method có điều kiện null check” là chưa đủ; cần kiểm tra **thứ tự đánh giá và điều kiện thống trị (*dominate*) sink**.

### 6.2. `return`, `throw` và cạnh ngoại lệ

```java
static int guardedDivision(int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count");
    }
    return 100 / count;
}
```

Đường **normal** đến phép chia có `count>0`. Đường `count<=0` **đã ném ngoại lệ**, không thể tiếp tục tới phép chia. Nếu analyzer gộp nhầm trạng thái trước/sau `throw`, nó có thể báo mẫu số 0 giả; nhưng một trace đúng phải ghi rõ **điểm kết thúc bất thường**.

Tương tự, một lời gọi có thể ném `IOException` rồi nhảy qua `finally` hoặc đi tới `catch`; chỉ nhìn thứ tự các dòng trong source mà không có CFG ngoại lệ có thể bỏ sót đường cleanup hoặc một đường lỗi thật.

## 7. Kiểm tra giả định: cái gì được chứng minh, cái gì được tin?

Một trong những thao tác quan trọng nhất khi xác minh kết quả là tách ba loại thông tin:

- **PROVEN (đã suy ra):** hệ quả từ các nhánh, lệnh gán và mô hình ngữ nghĩa đang xét.
- **ASSUMED (giả định):** hợp đồng, annotation, summary hoặc tiền đề mà tool nhận từ bên ngoài hay người dùng.
- **UNKNOWN (chưa biết):** giá trị/tác động bị thiếu thông tin, bị giới hạn bởi scope, không được mô hình hóa hoặc solver chưa kết luận.

Ví dụ một phương thức bên ngoài có annotation non-null:

```java
String name = externalService.currentName();
return name.length();
```

Nếu analyzer tin hợp đồng “`currentName()` luôn trả khác null khi hoàn thành bình thường”, nó có thể **không báo NPE**. Nhưng đó có thể là một **giả định** về implementation, không phải bằng chứng đã kiểm tra code trong thư viện. Nếu runtime implementation đôi khi trả null, hợp đồng sai gây nguy cơ **false negative**.

### 7.1. Ma trận những giả định thường gặp

| Loại giả định | Ví dụ | Nếu giả định sai thì sao? | Cách kiểm tra |
| --- | --- | --- | --- |
| **Entry point / tiền điều kiện** | `amount > 0` được coi là luôn đúng từ caller | Bỏ sót đầu vào 0 hoặc âm | Xem mọi caller và điểm vào bên ngoài |
| **Nullness contract** | Annotation nói return non-null | Bỏ sót dereference null | Đối chiếu implementation, test và tài liệu API |
| **Method summary** | Helper được mô hình hóa không sửa field | Bỏ sót ảnh hưởng heap | Xem body/callee/summary và alias |
| **Call graph** | Lời gọi interface chỉ có implementation A | Bỏ qua implementation B gây lỗi | Kiểm tra dependency injection, dynamic dispatch, runtime types |
| **Library/native model** | Method không ném hoặc không có side effect | Bỏ đường ngoại lệ/trạng thái thật | Tài liệu, bytecode, stub/model |
| **Integer semantics** | `int` bị xem như số nguyên vô hạn | Suy luận sai về overflow | Dùng Java 32-bit/bit-vector và kiểm tra biên |
| **Heap/alias** | Hai field hoặc receiver được coi độc lập | Phá quan hệ hoặc bỏ ghi qua alias | Xem points-to, ownership và field sensitivity |
| **Concurrency** | Chỉ một luồng sửa trạng thái | Không thấy race/interleaving | Xác nhận thread confinement, lock, happens-before |
| **Taint model** | Input được coi trusted hoặc sanitizer hợp lệ | Bỏ sót luồng nguy hiểm | Xem source, propagation, sanitizer, sink theo ngữ cảnh |
| **Analysis scope** | Mọi class liên quan được quét | Kết quả thiếu do excluded code | Kiểm tra target, classpath và run status |

Đây không phải danh sách “các giả định đều sai”. Nhiều giả định là **hợp đồng thiết kế hợp lệ**. Vấn đề là người review phải biết giả định nào đang được dùng để **không diễn giải kết quả quá phạm vi mà chúng cho phép**.

### 7.2. Mô hình có thể bảo thủ hoặc lạc quan

Khi không thấy thân callee, analyzer có thể:

1. Coi kết quả `int` là bất kỳ `int`, return tham chiếu là `MAYBE_NULL`, heap có thể bị sửa: **bảo thủ** với những thuộc tính liên quan, dễ xuất hiện warning thêm.
2. Dùng một summary/annotation đáng tin cậy để giữ quan hệ chi tiết và giảm chi phí.
3. Giả định phương thức “không sửa gì, không ném gì” dù không có cơ sở: **lạc quan**, có thể bỏ sót lỗi.
4. Báo `UNKNOWN` hoặc `INCOMPLETE` thay vì khẳng định an toàn khi thiếu thông tin.

Không có chính sách duy nhất cho mọi sản phẩm/rule. Khi phân tích false positive hay false negative, hãy xác định **công cụ cụ thể đã làm gì** với lời gọi không biết hành vi, chứ không suy đoán từ việc code gọi thư viện.

## 8. Gọi phương thức có thể phá ràng buộc trước đó

Xét một object có field tham chiếu:

```java
public final class CallbackExample {
    static final class Holder {
        String name;
    }

    static int lengthAfterCallback(Holder holder, Runnable callback) {
        if (holder.name == null) {
            return 0;
        }

        callback.run();
        return holder.name.length();
    }

    static int trigger() {
        Holder holder = new Holder();
        holder.name = "ok";
        return lengthAfterCallback(holder, () -> holder.name = null);
    }
}
```

Lời gọi `trigger()` có một đường NPE **thực**:

```text
1. holder.name = "ok"
2. Kiểm tra holder.name == null là false
3. callback.run() ghi holder.name = null
4. holder.name.length() -> NullPointerException
```

Ở đây ta đã biết `holder` và `callback` khác null trong `trigger`, nên không có ngoại lệ nào do receiver null che khuất đường cần xét. Quan trọng là **ràng buộc từ guard ở bước 2 không còn bền vững sau bước 3**.

### 8.1. Lần theo heap và alias

Giả sử `ℓH` biểu diễn object `Holder`:

```text
Trước guard:
    H(ℓH.name) = NON_NULL

Sau guard false:
    H(ℓH.name) = NON_NULL

Sau callback.run() thực tế:
    H(ℓH.name) = NULL

Tại sink:
    yêu cầu H(ℓH.name) != NULL -> bị vi phạm
```

Một analyzer chỉ giữ thông tin `holder.name != null` từ guard nhưng **giả định sai rằng callback không thể đổi heap** sẽ không nhìn thấy NPE. Đó là **nguy cơ false negative do summary/side-effect model sai**.

Ngược lại, nếu công cụ luôn xem mọi callback là “có thể sửa mọi field”, nó có thể phát cảnh báo thừa trên những callback thực sự không có quyền hay đường nào tới `holder`. Muốn loại false positive, cần **chứng minh** callback không sửa field liên quan, không chỉ dựa vào tên method.

### 8.2. Khi đưa vào chương trình đa luồng

Ngay cả khi không có callback, một field chia sẻ có thể bị luồng khác sửa giữa lần kiểm tra và lần đọc. Java Memory Model, `volatile`, monitor/`Lock`, atomic snapshot và ownership có thể ảnh hưởng việc một kết luận nullness còn đúng hay không.

Không được xem một proof tuần tự trên một local variable và một proof trên shared mutable field là tương đương. **Tính bất biến của quan hệ giữa guard và sink là một giả định cần kiểm chứng** khi có side effect hoặc concurrency.

## 9. Lời gọi liên phương thức: guard thuộc về caller hay callee?

Ví dụ:

```java
static int normalize(int amount) {
    if (amount <= 0) {
        return 0;
    }
    return amount;
}

static int guarded(int amount) {
    if (amount <= 0) {
        return 0;
    }
    return 100 / normalize(amount);
}

static int unguarded(int amount) {
    return 100 / normalize(amount);
}
```

Ở `guarded`, đường còn tới `normalize` đã có `amount>0`. Trong callee, nhánh `amount<=0` bất khả thi, nên `normalize(amount)=amount>0`. Phép chia an toàn trong phạm vi mã này.

Ở `unguarded`, `amount=0` có thể vào callee, trả 0 rồi gây NPE? **Không**: đây là **`ArithmeticException` do chia cho 0**, không phải NPE. Phân biệt đúng loại lỗi là bước đầu tiên khi đọc cảnh báo.

### 9.1. Một summary có thể gây khác biệt

| Summary của `normalize` | Ở caller `guarded` | Hệ quả |
| --- | --- | --- |
| Chỉ nói trả kiểu `int` | Có thể bằng 0 | Chưa chứng minh được an toàn |
| Nói `return >= 0` | Vẫn có thể bằng 0 | Có thể warning giả |
| Nói `amount > 0 ⇒ return = amount` | Mẫu số chắc chắn dương | Chứng minh an toàn |
| Nói sai `return > 0` trong mọi trường hợp | Che giấu đường `amount=0` tại `unguarded` | Có thể gây false negative |

Không phải cứ “nội tuyến phân tích” là luôn chính xác tuyệt đối hoặc cứ “summary” là thô. **Độ nhạy theo ngữ cảnh, đường đi và miền trừu tượng** quyết định analyzer còn giữ được các điều kiện của caller khi đi qua callee hay không.

### 9.2. Call graph và polymorphism

```java
interface DivisorPolicy {
    int divisor(int count);
}

final class PositivePolicy implements DivisorPolicy {
    public int divisor(int count) {
        return count == 0 ? 1 : count;
    }
}

final class IdentityPolicy implements DivisorPolicy {
    public int divisor(int count) {
        return count;
    }
}

final class PolicyConsumer {
    static int calculate(DivisorPolicy policy, int count) {
        return 100 / policy.divisor(count);
    }
}
```

Với `count=0` và receiver là `IdentityPolicy`, có đường chia cho 0; với receiver là `PositivePolicy`, không có đường chia cho 0 từ `count=0`. Một trace chỉ chọn `PositivePolicy` phải giải thích **vì sao `IdentityPolicy` không khả thi** trong entry point được quét.

Nếu call graph thiếu một implementation có thể được gọi, có thể bỏ sót lỗi. Nếu call graph cho thêm một implementation không thể đến được trong ngữ cảnh thật, analyzer có thể tạo warning giả. Những câu hỏi này liên quan đến **giả định kiểu động và cách xây call graph**, không chỉ ngữ nghĩa của toán tử chia.

## 10. Kiểm tra số học Java và ngoại lệ trước khi tin solver

Một cảnh báo trên biểu thức số học phải xét miền giá trị **đúng của Java**.

### 10.1. Overflow của `int`

```java
static boolean wrapsAround(int value) {
    return value + 1 < value;
}
```

Với `value=Integer.MAX_VALUE`, `value+1` trở thành `Integer.MIN_VALUE` vì số học `int` 32-bit, nên điều kiện là `true`. Một analyzer dùng số nguyên toán học vô hạn có thể suy luận nhầm rằng `X+1<X` vô nghiệm.

Đây không phải vấn đề solver “chạy chưa đủ lâu”; đó là **giả định sai về ngữ nghĩa phép toán**.

### 10.2. Chia, mảng và auto-unboxing

| Sink | Điều kiện an toàn tối thiểu | Ngoại lệ cần xét |
| --- | --- | --- |
| `a / b` với `int` | `b != 0` | `ArithmeticException` nếu `b=0` |
| `array[index]` | `array != null` và `0<=index<array.length` | NPE hoặc `ArrayIndexOutOfBoundsException` |
| `boxed + 1` với `Integer` | `boxed != null` trước unboxing | NPE |
| `optional.get()` | `optional != null` và có giá trị | NPE hoặc `NoSuchElementException` |
| `Integer.parseInt(text)` | Chuỗi là biểu diễn hợp lệ trong miền `int` | `NumberFormatException` |

Không được kết luận một trace bị sai chỉ vì không thấy một nhánh ở **source**: compiler có thể sinh auto-unboxing, kiểm tra mảng hoặc logic xử lý try-with-resources trong bytecode. Khi công cụ phân tích bytecode, cần đối chiếu source với lệnh mà rule thực sự xem là sink.

### 10.3. SAT, UNSAT, UNKNOWN và timeout có ý nghĩa gì?

| Kết quả suy luận | Điều có thể nói | Điều chưa được khẳng định |
| --- | --- | --- |
| **SAT** | Công thức có nghiệm theo mô hình | Nghiệm là đường runtime thật nếu model còn xấp xỉ sai |
| **UNSAT** | Công thức vô nghiệm theo mô hình | Mô hình đã bao phủ đúng mọi hành vi thật, nếu còn giả định sai |
| **UNKNOWN** | Bộ giải chưa xác định | Đường an toàn hoặc nguy hiểm |
| **Timeout** | Chưa giải xong trong ngân sách | Điều kiện lỗi là bất khả thi |
| **Không phân tích** | Rule/scope không chạy trên code liên quan | Không tồn tại lỗi |

**Không đánh đồng UNSAT với FALSE POSITIVE vô điều kiện.** Muốn bác warning về chương trình thật, cần tin rằng **công thức và mô hình** thực sự phản ánh các đường Java liên quan, bao gồm heap, external calls, overflow, exceptions và concurrency nếu chúng có ảnh hưởng.

## 11. Một quy trình xác minh trace theo từng bước

Khi gặp finding, hãy đi qua các bước sau; ghi lại cả bằng chứng và điểm chưa biết.

1. **Xác định rule và sink.** Ghi tên rule, vị trí Java/bytecode, loại vi phạm: NPE, phép chia, chỉ số mảng, tài nguyên hay sink bảo mật.
2. **Kiểm tra scope và trạng thái run.** Class/method có là analysis target không? Rule có bật không? Job hoàn tất hay timeout, bị skip hoặc dùng report cũ?
3. **Viết hợp đồng an toàn của sink.** Ví dụ `denominator!=0`, `receiver!=null` hoặc dữ liệu SQL không bị ghép vào cú pháp.
4. **Xác định nguồn giá trị.** Lần theo tham số, phép gán, nhánh, field, array và callee đã sinh giá trị tại sink.
5. **Liệt kê nhánh theo thứ tự đánh giá.** Viết cạnh `true/false` và điều kiện thực sự cần để vào mỗi cạnh; nhớ `&&`/`||`, ternary, `switch`, `return` và `throw`.
6. **Tích lũy path condition.** Ghi cả trạng thái của từng biến, không chỉ tên biến; gán lại biến thì cập nhật biểu thức ký hiệu.
7. **Tìm ràng buộc mâu thuẫn.** Có yêu cầu đồng thời `x>0` và `x<=0`, hoặc kết hợp giá trị từ hai nhánh không thể cùng xảy ra?
8. **Liệt kê giả định của tool.** Summary, annotation, call graph, nullness, heap/alias, Java integer semantics, threading và thư viện.
9. **Kiểm tra trạng thái tại sink.** Xem có nghiệm thật cho `PC ∧ Violation`, hay chỉ có mô hình trừu tượng rộng chứa trạng thái giả.
10. **Thử tái hiện đường lỗi.** Nếu tìm được witness, tạo test với input và trạng thái giống giả định của trace; nếu chưa tìm được, không coi một lần test âm tính là proof.
11. **Phân loại và sửa đúng nguyên nhân.** Bug thật thì sửa guard, hợp đồng hoặc code; warning giả thì làm rõ ràng buộc/mô hình, hoặc suppress có lý do và phạm vi nhỏ.
12. **Lưu bằng chứng và kiểm tra hồi quy.** Ghi commit, JDK/analyzer/version, classpath, rule ID, cấu hình, đường trace, giả định và kết quả xác minh.

### 11.1. Mẫu phiếu đọc cảnh báo

```text
Finding ID / Rule:
Module / Class / Method:
Source or bytecode location:
Sink and safety requirement:
Initial assumptions and entry point:
Value origin:
Chosen branches in order:
Path condition (PC):
Heap/callee side effects:
Tool/library/annotation assumptions:
PC ∧ violation: SAT / UNSAT / UNKNOWN / not available
Witness or counterproof:
Scan completion and scope:
Decision: true positive / false positive / inconclusive
Fix, tests, or justification for suppression:
```

Phiếu này không đòi hỏi mọi analyzer phải xuất SMT model. Nếu công cụ chỉ hiện một vài bước, ta có thể **tự lần lại** phần tương ứng bằng mã nguồn/bytecode, nhưng cần phân biệt phần **do tool báo** với phần **người review suy luận thêm**.

## 12. Ví dụ triage hoàn chỉnh: cảnh báo tại phép chia

Giả sử một bản báo cáo **minh họa** viết:

```text
Rule: POSSIBLE_ZERO_DIVISOR (tên giả định)
Method: BranchTraceDemo.safeRatio(boolean)
Sink: 100 / (quota-reserved)
Abstract quota: [6,10]
Abstract reserved: [5,9]
Potential denominator: [-3,5]
```

### 12.1. Bước 1 — Đọc điều kiện tại sink

Thuộc tính cần chứng minh:

```text
quota - reserved != 0
```

Không được đổi nó thành “quota luôn lớn hơn 0”, vì dù `quota>0`, hai giá trị vẫn có thể bằng nhau trong một chương trình khác.

### 12.2. Bước 2 — Truy ngược tất cả phép gán

Mã có đúng hai cặp:

```text
premium=true:  quota=10, reserved=9
premium=false: quota=6,  reserved=5
```

### 12.3. Bước 3 — Đối chiếu ràng buộc với trace

Nếu trace đề xuất `quota=6` và `reserved=6`, hỏi `reserved=6` được gán ở nhánh nào. Không có nhánh nào. Đây là **trạng thái giả** từ join khoảng độc lập.

### 12.4. Bước 4 — Kiểm tra giả định có thể thay đổi kết luận

- `premium` là boolean; chỉ có hai nhánh.
- `quota` và `reserved` là local `int`, không bị gán lại sau `if`.
- Không có lời gọi có side effect hoặc luồng khác ghi được vào **hai local primitives** đó.
- Các phép trừ `10-9` và `6-5` đều nằm trong miền `int`, không tràn.
- Một method như trên không nhận dữ liệu bên ngoài có thể thay các literal.

Như vậy, hai nhánh đều cho mẫu số 1. Nếu analyzer báo chia cho 0 **chỉ vì khoảng độc lập**, cảnh báo là false positive cho bản code này.

### 12.5. Bước 5 — Đối chiếu với warning thật

Ở `riskyRatio(0,true)`:

```text
requested = 0
requested < 0 = false
premium = true
denominator = requested = 0
100 / 0 -> ArithmeticException
```

Đường này có witness, không phải sản phẩm của phép join. Hành động hợp lý là xác định hợp đồng: `requested` có được bằng 0 không? Nếu không, validate đầu vào; nếu có, thay định nghĩa phép tính để xử lý mẫu số 0 một cách có chủ đích.

### 12.6. Cách sửa tùy hợp đồng

Nếu API yêu cầu số lượng dương:

```java
static int ratioRequirePositive(int requested, boolean premium) {
    if (requested <= 0) {
        throw new IllegalArgumentException("requested must be positive");
    }
    int denominator = premium ? requested : requested + 1;
    return 100 / denominator;
}
```

Trong Java `int`, với `requested>0`, nhánh không premium có thể overflow ở `requested=Integer.MAX_VALUE`: mẫu số trở thành `Integer.MIN_VALUE` (khác 0), nhưng kết quả có thể không có ý nghĩa nghiệp vụ. Vì vậy, **chặn chia cho 0 chưa đủ để bảo đảm mọi tính chất số học khác**.

Nếu API cho phép `requested=0`, có thể trả sentinel, một kiểu kết quả thể hiện “không thể tính”, hoặc quy tắc riêng tùy nghiệp vụ; không nên tự chọn trả 0 chỉ để xóa warning.

## 13. Kiểm thử tái hiện và phản chứng

Ví dụ JUnit 5 tương ứng với `BranchTraceDemo`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BranchTraceDemoTest {
    @Test
    void safeRatioIsSafeOnBothBooleanBranches() {
        assertEquals(100, BranchTraceDemo.safeRatio(true));
        assertEquals(100, BranchTraceDemo.safeRatio(false));
    }

    @Test
    void riskyRatioHasAConcreteZeroDivisor() {
        assertThrows(ArithmeticException.class,
                () -> BranchTraceDemo.riskyRatio(0, true));
    }

    @Test
    void riskyRatioNormalPathsCanReturn() {
        assertEquals(-1, BranchTraceDemo.riskyRatio(-1, true));
        assertEquals(50, BranchTraceDemo.riskyRatio(2, true));
        assertEquals(33, BranchTraceDemo.riskyRatio(2, false));
        assertEquals(100, BranchTraceDemo.riskyRatio(0, false));
    }

    @Test
    void callbackMayInvalidateEarlierNullCheck() {
        assertThrows(NullPointerException.class, CallbackExample::trigger);
    }
}
```

Ở `safeRatio`, hai ca test đồng thời kiểm tra **toàn bộ miền boolean của tham số duy nhất**; kết luận an toàn của phép chia còn được củng cố bằng suy luận từ hai nhánh. Ở `riskyRatio`, các ca test chỉ đại diện cho **một số** giá trị `int`; không có nghĩa mọi đầu vào đã được kiểm thử.

Trong bước soạn Knowledge này, code chỉ để người học dùng khi thực hành; **chưa chạy build, JUnit hoặc vòng Content QA**.

### 13.1. Nếu test không tái hiện được warning

Không nên vội ghi “false positive”. Có thể:

- Test chưa đi đúng **nhánh** mà trace mô tả.
- Dữ liệu giả lập khác trạng thái production hoặc caller contract.
- Lỗi phụ thuộc alias, callback, môi trường ngoài hoặc interleaving của luồng.
- Tool dùng một approximation quá rộng và không có witness thật.
- Analyzer thực sự tìm được lỗi nhưng test không khởi tạo đủ điều kiện.

Muốn bác một warning, cần **phản chứng cho mọi đường khả thi liên quan** hoặc xác định rõ **tiền đề áp dụng của rule không được thỏa**, không chỉ chứng minh một lần chạy không ném exception.

## 14. Đọc kết quả trong IDE, build và CI

### 14.1. IDE

IDE thường hiển thị cảnh báo cạnh một dòng nguồn. Ưu tiên xem **dòng tạo trạng thái**, đường gọi liên phương thức và thông tin nullness/range mà plugin cung cấp. Nếu chỉ có một tooltip “possible null”, hãy tự dựng guard và check như các mục trên.

IDE có thể phân tích một tập file đang mở hoặc phiên bản mã chưa được build đồng nhất với CI. Không nên dùng chênh lệch warning giữa IDE và pipeline làm bằng chứng một bên sai mà chưa đối chiếu source snapshot, dependency và rule configuration.

### 14.2. Build

Kiểm tra công cụ chạy trên source hay bytecode. Với bytecode, auto-unboxing, exception edge và try-with-resources có thể được compiler diễn tả khác với văn bản `.java`. Xác nhận đúng JDK, version, classpath và class target. Một trace trỏ vào line number cần được đối chiếu với artifact cùng revision.

Nếu cảnh báo biến mất sau khi đổi build profile, có thể do:

- Tool có thêm dữ liệu và chứng minh đường cũ bất khả thi.
- File/class/rule bị loại khỏi scope.
- Dependency hoặc method summary thay đổi.
- Suppression, baseline hoặc filter khác.
- Job chưa hoàn tất hoặc dùng report cũ.

### 14.3. CI

Một mẫu ghi nhận thực hành:

| Trường | Nội dung cần lưu |
| --- | --- |
| **Code** | Commit SHA, module, FQN của class/method |
| **Tool** | Tên/phiên bản analyzer và rule ID |
| **Build** | JDK, source/bytecode target, dependency/classpath |
| **Scope** | Source sets, excludes, entry points, classes/methods đã xét |
| **Run** | Completed, incomplete, timeout, skipped, cached |
| **Trace** | Giá trị nguồn, branch conditions, sink, method/heap effects |
| **Assumptions** | Annotation, contracts, library models, concurrency model |
| **Verdict** | True positive, false positive đã chứng minh, hoặc inconclusive |
| **Action** | Code fix, test hồi quy, model improvement hoặc suppression có giải thích |

**CI xanh không đồng nghĩa “mọi path an toàn”.** Quality gate có thể chỉ chặn finding trên ngưỡng severity hoặc các issue mới; những finding khác có thể nằm trong baseline. Cần xem raw report và trạng thái phân tích, không chỉ kết quả pass/fail.

## 15. Bài tập tự kiểm tra

**Câu 1.** Với `riskyRatio`, điều kiện nào đưa đến phép chia?

**Đáp án:** Phải qua cạnh false của `requested < 0`, tức `requested>=0`. Sau đó chương trình chọn nhánh `premium` để xác định mẫu số.

**Câu 2.** Một witness cụ thể cho chia cho 0 tại `riskyRatio` là gì?

**Đáp án:** `requested=0, premium=true`. Mẫu số bằng 0 và phép chia ném `ArithmeticException`.

**Câu 3.** Vì sao không thể kết luận nhánh `premium=false` luôn có mẫu số dương?

**Đáp án:** `requested+1` có thể tràn `int` khi `requested=Integer.MAX_VALUE`, thành `Integer.MIN_VALUE`. Nhánh này vẫn không có mẫu số 0 khi `requested>=0`.

**Câu 4.** Vì sao một analyzer dùng khoảng độc lập có thể cảnh báo tại `safeRatio`?

**Đáp án:** Nó giữ `quota∈[6,10]` và `reserved∈[5,9]` rồi suy ra hiệu thuộc `[-3,5]`, chứa 0. Nhưng hai cặp thật chỉ là `(10,9)` và `(6,5)`, hiệu luôn bằng 1.

**Câu 5.** Có phải khi công thức `PC ∧ violation` SAT thì luôn tìm được một đường runtime lỗi thật?

**Đáp án:** Không nhất thiết. Nếu công thức được tạo từ abstract state quá rộng, alias sai hoặc giả định thư viện không đúng, nghiệm có thể mô tả trạng thái giả; cần kiểm tra tính khả thi theo code Java.

**Câu 6.** `UNSAT` của một solver có tự chứng minh an toàn khi tool mô hình hóa `int` như số nguyên vô hạn không?

**Đáp án:** Không cho mọi thuộc tính Java. Kết luận UNSAT chỉ đúng theo mô hình; với overflow, mô hình số nguyên vô hạn có thể loại sai đường thật.

**Câu 7.** Trong `safelyHasText`, vế `!text.isBlank()` được đánh giá khi nào?

**Đáp án:** Chỉ khi `text != null` là true. Đó là tác dụng ngắn mạch của `&&`.

**Câu 8.** Tại sao `holder.name != null` trước `callback.run()` không đủ bảo đảm `holder.name.length()` an toàn?

**Đáp án:** Callback có thể sửa cùng đối tượng qua alias, đặt field thành null giữa guard và sink. Cần mô hình side effect liên phương thức.

**Câu 9.** Một method có annotation trả về non-null có phải đã được analyzer kiểm chứng implementation không?

**Đáp án:** Không mặc định. Analyzer có thể **tin annotation như hợp đồng**. Nếu hợp đồng sai, kết quả có thể bỏ sót NPE.

**Câu 10.** Vì sao một trace ghi “có thể null” chưa đủ để kết luận false positive?

**Đáp án:** Cần xem có đường thật đưa null tới sink hay không. “Có thể null” có thể biểu diễn một lỗi khả thi hoặc một trạng thái giả sau join; phải phân tích branch conditions, alias và assumptions.

**Câu 11.** Nếu công cụ bị timeout và không báo issue, kết luận đúng là gì?

**Đáp án:** Chưa có bằng chứng an toàn cho phần chưa phân tích; đó là kết quả **incomplete/inconclusive**, không phải “đã chứng minh không có lỗi”.

**Câu 12.** Khi xử lý cảnh báo security taint, cần tìm thêm điều kiện nào ngoài nhánh Java?

**Đáp án:** Nguồn không tin cậy, đường truyền taint, sanitizer có hiệu lực với sink cụ thể, call graph, model thư viện, và điều kiện dữ liệu thật có thể đi tới sink.

**Câu 13.** Tại sao xem chỉ line numbers trong stack-like trace dễ dẫn tới nhầm?

**Đáp án:** Line numbers không mã hóa đầy đủ điều kiện nhánh, state transformations, exception edges, heap alias hay hợp đồng callee. Cần dựng trạng thái và `PC` cho đường được mô tả.

**Câu 14.** Khi nào nên suppress một cảnh báo?

**Đáp án:** Chỉ sau khi có bằng chứng rule không áp dụng hoặc đường vi phạm bất khả thi trong phạm vi liên quan, và ghi chú lý do cụ thể. Không suppress chỉ vì vài lần chạy không gặp lỗi.

## Ghi nhớ

- **Trace hữu ích phải có đường đi và trạng thái:** entry → nhánh → gán/heap → lời gọi → sink. Một chuỗi line numbers không đủ.
- **Tích lũy path condition** để phân biệt đường lỗi thực sự khả thi với trạng thái giả do phép join hoặc summary quá thô.
- **Xác minh giả định** về hợp đồng, annotation, kiểu số Java, callee, alias, concurrency và scope trước khi tin kết luận SAT/UNSAT hoặc một warning.
- **True positive** cần đường lỗi khả thi; **false positive** cần phản chứng; **UNKNOWN/incomplete** không phải một lời khẳng định an toàn.
- Với Java trong **IDE, build, CI**, hãy lưu **rule ID → điều kiện nhánh → mô hình/giả định → phản ví dụ hoặc chứng minh → quyết định và kiểm thử**, để việc sửa lỗi hay suppress có thể được xem xét lại.
