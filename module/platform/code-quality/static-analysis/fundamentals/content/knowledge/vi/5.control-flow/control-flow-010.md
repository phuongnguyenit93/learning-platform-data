# Vẽ CFG cho một phương thức Java rồi đối chiếu với mã nguồn

## Mục tiêu học tập

Trong phân tích tĩnh Java, việc **đọc chương trình như một chuỗi dòng lệnh** thường chưa đủ: có lệnh chỉ chạy khi điều kiện đúng, có lệnh bị bỏ qua bởi `continue` hoặc `break`, có vòng lặp quay lại điều kiện, và có đường kết thúc bằng ngoại lệ. **Đồ thị luồng điều khiển** (*control-flow graph*, CFG) biểu diễn những khả năng chuyển quyền điều khiển đó.

Trong phạm vi module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, CFG là một nền tảng để phân tích luồng dữ liệu, diễn giải trừu tượng, đánh giá cảnh báo lỗi/bảo mật và đối chiếu kết quả phân tích mã nguồn hoặc bytecode Java với các dòng cần sửa trong IDE, build và CI.

Sau bài học, bạn có thể:

1. Giải thích nút, cạnh, *basic block*, entry, normal exit, exceptional exit và cạnh quay lại vòng lặp trong CFG.
2. **Tự vẽ CFG cho một phương thức Java** có rẽ nhánh, `for`, `continue`, `break`, `throw` và `return`.
3. Chỉ rõ mỗi nút CFG ứng với dòng Java nào, kể cả trường hợp một dòng nguồn chứa nhiều hoạt động điều khiển.
4. Đi theo CFG bằng đầu vào cụ thể và phân biệt một đường đi trên đồ thị với một đường thực sự khả thi.
5. Nhận diện cách xử lý `&&`/`||`, ngoại lệ, `try`/`catch`/`finally` và khác biệt giữa CFG cấp nguồn và CFG cấp bytecode.
6. Dùng CFG để điều tra cảnh báo phân tích tĩnh và đánh giá bằng chứng kiểm thử.

## 1. CFG biểu diễn điều gì?

CFG là **đồ thị có hướng** `G = (V, E)`:

- `V` là tập **nút**: tùy cách biểu diễn, một nút có thể là một câu lệnh, một instruction bytecode, hoặc một *basic block* gồm nhiều lệnh liên tiếp.
- `E` là tập **cạnh có hướng**: `A → B` nghĩa là sau khi thực hiện phần mã tương ứng với `A`, quyền điều khiển **có thể** chuyển sang `B`.
- **Entry** là điểm bắt đầu phần thân phương thức. **Normal exit** biểu diễn kết thúc bình thường (qua `return` hoặc hết thân phương thức `void`); **exceptional exit** biểu diễn ngoại lệ thoát khỏi phương thức.
- **Cạnh điều kiện** thường gắn nhãn `true`/`false`; **back edge** hướng về vị trí lặp lại khi một vòng lặp quay về kiểm tra điều kiện.

Một **basic block** có đúng một lối vào ở đầu và một lối ra ở cuối khi xét các cạnh điều khiển đã mô hình hóa: khi đi vào block, các lệnh nội bộ chạy tuần tự, không có nhánh nhảy vào giữa block hoặc nhảy ra trước lệnh cuối. Lệnh cuối có thể là nhánh, lời gọi có khả năng thoát bất thường, `return` hoặc `throw`, tùy mức độ chi tiết của CFG.

| Khái niệm | Trên CFG | Câu hỏi mà người đọc giải đáp |
| --- | --- | --- |
| Nhánh `if` | Một điểm điều kiện với các cạnh `true`/`false` | Đường nào được chọn khi điều kiện thay đổi? |
| Vòng `for`/`while` | Điều kiện lặp, phần thân và cạnh quay lại | Lệnh nào có thể chạy nhiều lần? |
| `continue` | Cạnh đến bước kiểm tra tiếp theo; với `for`, thường qua **bước cập nhật** | Phần còn lại của vòng hiện tại bị bỏ qua ở đâu? |
| `break` | Cạnh rời vòng lặp hoặc `switch` được gắn nhãn tương ứng | Lệnh nào chạy sau khi thoát cấu trúc đó? |
| `return` | Cạnh đến normal exit | Đường nào kết thúc phương thức thành công? |
| `throw` không được bắt trong phương thức | Cạnh đến exceptional exit | Đường nào kết thúc bất thường? |
| `catch`/`finally` | Cạnh xử lý ngoại lệ và đường thực thi dọn dẹp | Điều gì vẫn chạy khi thân `try` ném ngoại lệ hoặc rời khỏi khối? |

**CFG mô tả khả năng chuyển điều khiển**, không trực tiếp cho biết giá trị biến. Để xác định một cạnh có thực sự khả thi với đầu vào cụ thể, cần kết hợp điều kiện nhánh, trạng thái chương trình và **phân tích luồng dữ liệu**. Một CFG xấp xỉ bảo thủ có thể chứa cạnh không thể đi qua trong thực tế.

## 2. Phương thức Java dùng xuyên suốt bài học

Xét một phương thức cộng các phần tử của mảng cho đến khi gặp giá trị vượt `limit`. Giá trị âm bị bỏ qua. Nếu mảng `null`, phương thức ném ngoại lệ.

Các nhãn `L01`–`L19` là **số dòng để đối chiếu sơ đồ**, được viết dưới dạng comment để ví dụ vẫn là Java hợp lệ. Nếu lưu nguyên đoạn mã vào một file mà không thêm dòng phía trước, các nhãn tương ứng với vị trí dòng trong file.

```java
public final class CartAnalyzer {                         // L01
    static int sumUntilLimit(int[] values, int limit) {   // L02
        if (values == null) {                             // L03
            throw new IllegalArgumentException("values");// L04
        }                                                 // L05
        int sum = 0;                                      // L06
        for (int i = 0; i < values.length; i++) {         // L07
            int value = values[i];                        // L08
            if (value < 0) {                              // L09
                continue;                                 // L10
            }                                             // L11
            if (value > limit) {                          // L12
                break;                                    // L13
            }                                             // L14
            sum += value;                                 // L15
        }                                                 // L16
        return sum;                                       // L17
    }                                                     // L18
}                                                         // L19
```

Ta muốn trả lời ba câu hỏi:

- **Đường nào dẫn đến `throw`?** Khi `values == null` tại `L03`.
- **Khi nào `L15` được thực hiện?** Chỉ sau khi có phần tử trong mảng, `value >= 0` và `value <= limit`.
- **`continue` và `break` đi đến đâu?** `continue` ở `L10` đi đến bước `i++` của `for`, sau đó kiểm tra điều kiện lặp; `break` ở `L13` đi thẳng đến `return sum` sau vòng lặp.

## 3. Tách câu lệnh thành các nút và basic block

### 3.1. Xác định những chỗ quyền điều khiển có thể đổi hướng

Đọc các dòng mã nguồn từ trên xuống, đánh dấu:

1. **Entry:** bắt đầu phương thức `sumUntilLimit`.
2. **`L03`:** điều kiện `values == null`, có nhánh đúng và sai.
3. **`L04`:** `throw` làm kết thúc đường thực thi hiện tại bằng ngoại lệ.
4. **`L06` và phần khởi tạo ở `L07`:** gán `sum = 0`, `i = 0`.
5. **Phần kiểm tra ở `L07`:** `i < values.length` quyết định vào thân vòng hay thoát vòng.
6. **`L08`–`L09`:** lấy phần tử và kiểm tra phần tử âm.
7. **`L10`:** `continue` bỏ qua các lệnh còn lại của thân vòng, chuyển đến **phần cập nhật ở `L07`**.
8. **`L12`–`L13`:** kiểm tra vượt ngưỡng; `break` rời vòng và chuyển đến `L17`.
9. **`L15`:** cộng vào `sum`; sau đó tới bước tăng `i` của `for`.
10. **`L17`:** trả `sum` rồi kết thúc bình thường.

Chú ý dòng `L07` mang **ba việc khác nhau** của cấu trúc `for`: khởi tạo `i = 0`, kiểm tra `i < values.length` và cập nhật `i++`. Chúng phải được biểu diễn ở **những vị trí luồng điều khiển khác nhau** dù cùng nằm trên một dòng nguồn.

### 3.2. Bảng nút CFG cấp mã nguồn

Ta dùng các block dưới đây. Đây là **một cách chia block hợp lệ phục vụ giảng giải**, không phải tên/định dạng bắt buộc của công cụ Java.

| Nút | Dòng mã nguồn | Hành động | Các nút tiếp theo |
| --- | --- | --- | --- |
| `Entry` | Trước `L03` | Vào phương thức | `B1` |
| `B1` | `L03` | `values == null`? | Đúng → `B2`; sai → `B3` |
| `B2` | `L04` | `throw IllegalArgumentException` | `ExitException` |
| `B3` | `L06`, khởi tạo `L07` | `sum = 0; i = 0` | `B4` |
| `B4` | Kiểm tra `L07` | `i < values.length`? | Đúng → `B5`; sai → `B10` |
| `B5` | `L08` | `value = values[i]` | `B6` |
| `B6` | `L09`–`L10` | `value < 0`? | Đúng (`continue`) → `B9`; sai → `B7` |
| `B7` | `L12`–`L13` | `value > limit`? | Đúng (`break`) → `B10`; sai → `B8` |
| `B8` | `L15` | `sum += value` | `B9` |
| `B9` | Phần cập nhật `L07` | `i++` | `B4` |
| `B10` | `L17` | `return sum` | `ExitNormal` |
| `ExitNormal` | Sau `return` | Kết thúc bình thường | Không có |
| `ExitException` | Sau `throw` | Kết thúc bất thường | Không có |

Ở đồ thị này, đường đi ném ngoại lệ **tường minh** tại `L04` được thể hiện riêng. Những khả năng ngoại lệ/hỏng tài nguyên khác từ thư viện hoặc môi trường có thể cần thêm cạnh, tùy phạm vi phân tích; ta chưa đưa chúng vào bản CFG minh họa để dễ theo dõi.

## 4. Vẽ CFG đầy đủ cho phương thức

```mermaid
flowchart TD
    E([Entry]) --> B1{"B1 · L03: values == null?"}
    B1 -- "Đúng" --> B2["B2 · L04: throw IllegalArgumentException"]
    B2 --> EX([ExitException])
    B1 -- "Sai" --> B3["B3 · L06, L07: sum = 0; i = 0"]
    B3 --> B4{"B4 · L07: i < values.length?"}
    B4 -- "Sai: hết mảng" --> B10["B10 · L17: return sum"]
    B4 -- "Đúng: còn phần tử" --> B5["B5 · L08: value = values[i]"]
    B5 --> B6{"B6 · L09: value < 0?"}
    B6 -- "Đúng: continue (L10)" --> B9["B9 · L07: i++"]
    B6 -- "Sai" --> B7{"B7 · L12: value > limit?"}
    B7 -- "Đúng: break (L13)" --> B10
    B7 -- "Sai" --> B8["B8 · L15: sum += value"]
    B8 --> B9
    B9 -- "Lặp lại" --> B4
    B10 --> NX([ExitNormal])
```

Đọc đồ thị theo chiều mũi tên:

1. Nếu mảng `null`, đi `Entry → B1 → B2 → ExitException`. Các block vòng lặp và `return` không chạy.
2. Nếu mảng không `null`, đi qua `B3` để khởi tạo. Từ `B4`, mỗi vòng chỉ tiếp tục nếu chỉ số còn nằm trong mảng.
3. Nếu phần tử âm, đường `B6 → B9 → B4` là một lần **`continue`**, nên không đi qua `B7` hoặc `B8` trong lượt đó.
4. Nếu phần tử vượt `limit`, đường `B7 → B10 → ExitNormal` là **`break`**. Không đi qua `B9`, vì đã rời vòng lặp.
5. Nếu phần tử không âm và không vượt ngưỡng, đường `B7 → B8 → B9 → B4` cộng dồn rồi quay lại kiểm tra vòng lặp.
6. Khi điều kiện ở `B4` sai, đường `B4 → B10 → ExitNormal` trả về tổng.

**Lỗi vẽ rất hay gặp:** vẽ cạnh `continue` trực tiếp đến đầu thân vòng (`B5`). Với vòng `for`, `continue` thường chuyển đến **biểu thức cập nhật** (`i++`) trước khi kiểm tra điều kiện cho lần lặp kế tiếp. Bỏ `B9` khỏi đường này có thể làm mô hình lặp sai và tạo ra đường chạy vô hạn không đúng với mã.

## 5. Đối chiếu CFG bằng một lần chạy cụ thể

Xét lời gọi:

```java
int result = CartAnalyzer.sumUntilLimit(
        new int[] {2, -1, 3, 9, 1}, 5);
System.out.println(result); // 5
```

| Lượt | `i` khi vào thân | `value` | Điều kiện/đường đi | `sum` sau lượt |
| ---: | ---: | ---: | --- | ---: |
| 1 | 0 | 2 | `B6` sai, `B7` sai → `B8` cộng 2 → `B9` | 2 |
| 2 | 1 | -1 | `B6` đúng → `continue` → `B9` | 2 |
| 3 | 2 | 3 | `B6` sai, `B7` sai → `B8` cộng 3 → `B9` | 5 |
| 4 | 3 | 9 | `B6` sai, `B7` đúng → `break` → `B10` | 5 |

Phần tử ở vị trí 4 (`1`) **không được đọc**, vì vòng lặp đã kết thúc bởi `break` ở lượt trước.

Đối chiếu thêm những đầu vào khác:

| Đầu vào | Đường đi nổi bật | Kết quả |
| --- | --- | --- |
| `null`, `5` | `B1 → B2` | Ném `IllegalArgumentException` |
| Mảng rỗng `[]`, `5` | `B3 → B4` sai → `B10` | `0` |
| `[ -2, -3 ]`, `5` | Hai lần `B6 → B9`, rồi `B4` sai | `0` |
| `[ 2, 3 ]`, `5` | Hai lần `B8`, rồi `B4` sai | `5` |
| `[ 2, 9, 1 ]`, `5` | Một lần `B8`, rồi `B7` đúng → `B10` | `2` |

Đường đi trong bảng là **hành vi đã xác định bằng lập luận với đầu vào cụ thể**. Nếu chạy test và ghi nhận kết quả, ta có thêm bằng chứng quan sát thực tế. Bản CFG còn biểu diễn nhiều đường đi **có thể** xảy ra với các đầu vào khác.

## 6. Đối chiếu từng cạnh với điều kiện dữ liệu

CFG cho biết có đường `B6 → B7`; phân tích luồng dữ liệu bổ sung rằng cạnh này chỉ đi qua khi **`value >= 0`**. Tương tự:

| Cạnh | Điều kiện để đi qua | Điều suy ra khi tới nút đích |
| --- | --- | --- |
| `B1 → B3` | `values != null` | Có thể đọc `values.length` nếu không có tác động ngoài mô hình |
| `B4 → B5` | `i < values.length` | Kết hợp với `i` khởi đầu 0 và tăng mỗi vòng: `0 <= i < values.length` |
| `B6 → B7` | `value >= 0` | Giá trị đang xét không âm |
| `B7 → B8` | `value <= limit` | Kết hợp với cạnh trước: `0 <= value <= limit` |
| `B7 → B10` | `value > limit` | Dừng do `break`, không cộng phần tử này |
| `B4 → B10` | `i >= values.length` | Dừng do duyệt hết mảng |

Ta có thể chứng minh ở `B5` rằng chỉ số mảng hợp lệ trên đường đi bình thường, nhờ điều kiện vòng lặp và cách cập nhật `i`. Tuy nhiên, **không được suy rằng `sum` luôn không âm** chỉ vì các giá trị được cộng không âm: `sum` có kiểu Java `int` và phép cộng có thể **tràn số**. Ví dụ:

```java
int actual = CartAnalyzer.sumUntilLimit(
        new int[] {1_500_000_000, 1_500_000_000}, Integer.MAX_VALUE);
System.out.println(actual); // -1294967296: int bị tràn
```

Đây là lý do **CFG và phân tích dữ liệu phải kết hợp với ngữ nghĩa Java**. CFG chỉ giữ đường đi; một analyzer dùng miền số học đúng cho `int`, hoặc kiểm tra trước để loại trừ tràn, mới suy luận chính xác về giá trị `sum`.

### Dominator và điều kiện bảo vệ

Một nút `D` **thống trị** (*dominates*) nút `N` nếu mọi đường từ Entry đến `N` đều đi qua `D`. Trong CFG trên, `B1` thống trị `B4`: trước khi bắt đầu vòng lặp, mọi đường đều đi qua kiểm tra `values == null`. Vì nhánh `null` ở `B1` kết thúc bằng `throw`, **mọi đường bình thường tới `B4` đều đã chọn nhánh `values != null`**.

Khi đọc cảnh báo `Possible null dereference` tại `values.length`, cần hỏi analyzer có biết quan hệ này hay không. Nếu không nhận ra rằng nhánh `null` không thể tới `B4`, công cụ có thể báo false positive; nếu bỏ qua đường gây lỗi khác thật sự tồn tại, công cụ lại có thể bỏ sót vấn đề.

## 7. Phân biệt đường đi của CFG với đường đi khả thi

**Đường đi cú pháp** là một chuỗi cạnh tồn tại trong CFG; **đường đi khả thi** là chuỗi cạnh có ít nhất một bộ đầu vào/trạng thái hợp lệ tạo ra được khi thực thi. Không phải mọi tổ hợp nhánh đều khả thi.

Ví dụ:

```java
static boolean impossible(int x) {
    if (x > 10) {
        if (x < 0) {
            return true;
        }
    }
    return false;
}
```

Một CFG thuần cấu trúc vẫn có thể chứa đường **cả hai điều kiện đều đúng**. Nhưng không có cùng một giá trị `int x` nào vừa lớn hơn 10 vừa nhỏ hơn 0; đường đó **bất khả thi**. Phân tích nhạy với đường đi (*path-sensitive analysis*) có thể loại bỏ nó khi truyền điều kiện từ nút trước sang nút sau.

Với các vòng lặp, số đường đi cú pháp có thể rất lớn hoặc vô hạn nếu cho phép đi qua cạnh quay lại bao nhiêu lần tùy ý. Phân tích tĩnh thường dùng **điểm bất động (fixed point)**, phép nhập trạng thái (*join*) và đôi khi **widening** để suy luận toàn bộ lượt lặp mà không liệt kê từng đường. Việc xấp xỉ có thể làm phát sinh cảnh báo không khả thi; đó là một trong những nguyên nhân của false positive.

## 8. Khi Java có `&&`, `||`, `?:` và `switch`

Đừng luôn gộp cả một dòng điều kiện thành một nút nguyên tử. Java đánh giá `&&` và `||` **ngắn mạch** (*short-circuit*), theo thứ tự trái sang phải: có nhánh mà toán hạng thứ hai không được đánh giá.

```java
static int lengthIfEnabled(String text, boolean enabled) {
    if (enabled && text != null) {
        return text.length();
    }
    return 0;
}
```

CFG cần cho thấy 

```mermaid
flowchart TD
    A([Entry]) --> B{"enabled?"}
    B -- "false" --> R0["return 0"]
    B -- "true" --> C{"text != null?"}
    C -- "false" --> R0
    C -- "true" --> R1["return text.length()"]
    R0 --> X([ExitNormal])
    R1 --> X
```

Nếu `enabled` là `false`, biểu thức `text != null` không được đánh giá. Nếu nó là `true` và `text` không `null`, đường đến `text.length()` mới khả thi. Đọc các nhánh này giúp analyzer chứng minh lời gọi `length()` an toàn đối với nguy cơ `null` trong ví dụ.

Tương tự, `a || b` bỏ qua `b` khi `a` đúng; toán tử điều kiện `condition ? x : y` chỉ đánh giá một trong `x` hoặc `y`. Với `switch`, có thể có nhiều cạnh theo nhãn `case`, nhánh `default`, cách kết thúc bằng `break` và các trường hợp **fall-through** ở cú pháp `switch` dạng câu lệnh cổ điển. Khi có `switch` expression và `yield`, cần mô hình hóa cách tạo giá trị của biểu thức thay vì giả định mọi `case` rơi xuống nhánh tiếp theo.

## 9. Cạnh ngoại lệ, `try`/`catch`/`finally` và độ chi tiết của CFG

### 9.1. Cạnh thông thường chưa đủ mô tả mọi kết quả

Một lời gọi phương thức có thể trả về bình thường hoặc ném ngoại lệ; một phép toán như chia số nguyên cũng có thể ném `ArithmeticException` khi mẫu số bằng 0. Analyzer cần quyết định có thêm những **exceptional edge** nào từ instruction có thể gây ngoại lệ. Một CFG chỉ có cạnh bình thường là chưa đủ nếu quy tắc đang kiểm tra lỗi ngoại lệ hoặc đóng tài nguyên.

```java
static int parseOrZero(String raw) {
    try {
        return Integer.parseInt(raw);
    } catch (NumberFormatException e) {
        return 0;
    }
}
```

Trong ví dụ này:

- Nếu `parseInt` trả về bình thường, đường `try` dẫn tới `return` kết quả phân tích được.
- Nếu `parseInt` ném `NumberFormatException`, có cạnh ngoại lệ vào `catch`, rồi trả `0`.
- Nếu có ngoại lệ hoặc lỗi thuộc loại **không được `catch` này bắt**, nó thoát khỏi phương thức theo đường bất thường; mô hình đầy đủ phụ thuộc tập ngoại lệ analyzer xét.

### 9.2. `finally` là một phần của luồng điều khiển

```java
static int withCleanup(boolean fail) {
    try {
        if (fail) {
            throw new IllegalStateException("failed");
        }
        return 1;
    } finally {
        System.out.println("cleanup");
    }
}
```

Trong thực thi thông thường, khối `finally` chạy **cả trước khi phương thức trả 1 lẫn trước khi ngoại lệ thoát ra**. Nếu chính `finally` hoàn tất bất thường, nó có thể thay đổi kết quả rời phương thức; quy tắc này phải được xét khi dựng CFG. Cũng cần cân nhắc các hoạt động `try-with-resources` được compiler chuyển thành thao tác đóng tài nguyên và xử lý ngoại lệ.

**Nguyên tắc:** vẽ trước các cạnh điều khiển tường minh, rồi bổ sung các cạnh ngoại lệ phù hợp phạm vi phân tích. Không cần gán mọi trường hợp ngoại lệ của JVM vào sơ đồ nhập môn, nhưng phải nói rõ nếu chúng đang bị lược bỏ.

## 10. Đối chiếu CFG cấp source với CFG cấp bytecode

Ở mức source, ta có những nút dễ đọc như `if`, `for`, `continue` và `break`. Khi biên dịch, Java compiler chuyển chúng thành các instruction như **nhảy có điều kiện, nhảy vô điều kiện, tải/lưu biến, gọi phương thức, `ireturn` và `athrow`**.

```mermaid
flowchart LR
    SRC["Java source: L03, L07, L09, L12..."] --> COMP["Compiler Java"]
    COMP --> BC["Bytecode: offsets, if*, goto, iinc, ireturn, athrow..."]
    BC --> CFG["CFG bytecode: basic blocks theo điểm nhảy"]
    BC --> META["LineNumberTable + SourceFile (nếu có)"]
    CFG --> MAP["Đối chiếu vị trí cảnh báo"]
    META --> MAP
    MAP --> SRC
```

Có thể dùng các lệnh sau trong một dự án Java có sẵn mã ví dụ để khám phá biểu diễn thực tế:

```bash
javac -g:lines,source,vars CartAnalyzer.java
javap -c -l -p CartAnalyzer
```

Với `javap -c`, quan sát các offset của instruction và đích nhảy; với `javap -l`, quan sát bảng dòng nguồn (và biến cục bộ nếu có). **Không được mặc định số offset bytecode là số dòng Java**:

- Một dòng như `L07` có thể sinh instruction cho ba vị trí CFG khác nhau: khởi tạo, điều kiện, cập nhật.
- `continue` và `break` có thể trở thành các lệnh `goto` đến địa chỉ khác nhau.
- Những phép biến đổi của compiler có thể thêm block, thay đổi bố cục nhánh hoặc gộp thao tác.
- `LineNumberTable` ánh xạ các `start_pc` tới số dòng nhưng không luôn là ánh xạ một-một.
- `SourceFile` thường cung cấp tên file nguồn; đường dẫn nguồn phù hợp còn phụ thuộc package, source root, phiên bản artifact và build.

Vì vậy, bản CFG cấp bytecode có thể trông khác sơ đồ cấp nguồn mà vẫn mô tả tương đương các đường điều khiển cần thiết. Khi điều tra cảnh báo của một công cụ phân tích bytecode như SpotBugs, hãy đối chiếu **đúng class file từ build đang được quét** với source cùng revision, không chỉ nhìn file đang mở trong IDE. Các công cụ phân tích source như Error Prone có điểm khởi đầu và cách gắn vị trí khác.

## 11. Dùng CFG để giải thích cảnh báo của static analyzer

Giả sử công cụ báo `Possible null dereference` tại biểu thức `values.length` ở `L07`. Cách đọc có căn cứ là:

1. **Xác định sink:** nơi dereference là việc đọc `values.length` trong `B4`.
2. **Tìm các predecessor:** đường đến `B4` bắt đầu từ `B1 → B3`, hoặc quay lại qua `B9`.
3. **Xem nhánh bảo vệ:** từ `B1`, nếu `values == null` thì đi `B2 → ExitException`; chỉ nhánh `values != null` mới đến `B3` và `B4`.
4. **Đánh giá liệu dữ liệu có thay đổi:** trong ví dụ, tham chiếu `values` là tham số cục bộ và không bị gán lại; mã trong vòng lặp cũng không đổi nó thành `null`.
5. **Kết luận theo mô hình:** trên các đường bình thường tới `B4`, `values` khác `null`. Cảnh báo tại chỗ này có thể là **false positive** nếu công cụ bỏ qua quan hệ nhánh; nhưng một báo cáo không nêu đủ ngữ cảnh cũng có thể đang nói tới lỗi khác, vì vậy cần đọc rule và path thực tế.

Một cảnh báo khác có thể xuất hiện tại `L15`: **integer overflow**. Đường `B6` sai và `B7` sai bảo đảm phần tử đang cộng không âm và không vượt `limit`, nhưng không chứng minh phép cộng với `sum` không tràn. Khi đó ta cần phân tích miền giá trị qua nhiều vòng lặp, không chỉ xem khả năng đến được `B8`.

| Tình huống cảnh báo | Phần CFG cần điều tra | Thông tin bổ sung cần có |
| --- | --- | --- |
| Null dereference | Cạnh từ guard đến điểm sử dụng | Điều kiện khác `null` có còn hiệu lực trên mọi đường không? |
| Chia cho 0 / overflow | Các nhánh kiểm tra và vòng lặp trước phép toán | Miền số nguyên Java, phép toán trung gian, ràng buộc đầu vào |
| Resource leak | Mọi đường rời phương thức, kể cả ngoại lệ | Điểm mở/đóng tài nguyên và `finally`/`try-with-resources` |
| Dead/unreachable code | Khả năng đến được nút từ Entry | Hằng số, điều kiện mâu thuẫn, compiler và rule cụ thể |
| Taint flow | Đường từ nguồn dữ liệu đến sink, kể cả qua lời gọi | Luồng dữ liệu liên phương thức, sanitizer và điều kiện nhánh |

## 12. CFG và kiểm thử: coverage chứng minh điều gì?

Đồ thị hỗ trợ thiết kế ca kiểm thử:

- **Node/statement coverage:** mỗi nút hoặc dòng được yêu cầu đã chạy ít nhất một lần.
- **Branch/edge coverage:** mỗi nhánh hoặc cạnh được yêu cầu đã chạy, chẳng hạn cả `B6 → B9` và `B6 → B7`.
- **Path coverage:** các đường đi được chạy; với vòng lặp, số đường có thể không hữu hạn khi xét mọi số lần lặp, nên thường chỉ kiểm tra tập đường tiêu biểu.

Với `CartAnalyzer`, những ca như `null`, `[]`, mảng chỉ có số âm, mảng có số hợp lệ, mảng có phần tử vượt `limit` giúp kích hoạt các nhánh trọng yếu. Tuy vậy, **100% branch coverage không chứng minh không có lỗi**: các giá trị rất lớn vẫn có thể làm `sum += value` tràn; kiểm thử cũng chỉ chứng minh những lần thực thi được quan sát và đo lường.

Một tập ca kiểm thử có thể hữu ích:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CartAnalyzerTest {
    @Test
    void emptyArraySkipsLoop() {
        assertEquals(0, CartAnalyzer.sumUntilLimit(new int[] {}, 5));
    }

    @Test
    void continueAndBreakTakeCorrectEdges() {
        assertEquals(5, CartAnalyzer.sumUntilLimit(
                new int[] {2, -1, 3, 9, 1}, 5));
    }

    @Test
    void nullArrayTakesExceptionalExit() {
        assertThrows(IllegalArgumentException.class,
                () -> CartAnalyzer.sumUntilLimit(null, 5));
    }
}
```

Cần xem kết quả công cụ đo coverage thực tế để biết những cạnh nào đã được thực thi; bảng ca kiểm thử trên chỉ minh họa ý đồ, không khẳng định một tỷ lệ coverage đã được đo.

## 13. Quy trình vẽ và kiểm tra CFG trong công việc thực tế

1. **Chọn đúng phương thức và phiên bản mã.** Đảm bảo source khớp với class/commit mà công cụ phân tích, build hoặc CI đang kiểm tra.
2. **Khoanh vùng entry/exit.** Liệt kê các `return`, `throw`, vị trí có thể rời phương thức bằng ngoại lệ.
3. **Đánh dấu branch và vòng lặp.** Chú ý `if`, `switch`, `?:`, `&&`, `||`, các loại vòng lặp, `break`, `continue` và các cấu trúc xử lý ngoại lệ.
4. **Chia basic block.** Tách ở nơi có đích nhảy, ngay sau lệnh rẽ nhánh hoặc kết thúc, và nơi luồng từ nhiều nhánh hợp lại.
5. **Thêm cạnh có nhãn.** Mỗi điều kiện phải có các kết quả tương ứng. Với `for`, đặt cạnh `continue` qua bước cập nhật. Với `break`, nối đến khối sau vòng hoặc `switch` đích.
6. **Gắn mỗi block với dòng nguồn.** Ghi cả các phần hoạt động khác nhau của cùng một dòng (như init/test/update ở `for`). Nếu xem bytecode, tra `LineNumberTable` và lưu ý mã được compiler sinh.
7. **Đi thử ít nhất bốn loại đường.** Nhánh đúng/sai, vòng lặp không chạy, vòng lặp chạy nhiều lần, các đường `break`/`continue`/`throw`/`return`.
8. **Thêm dữ kiện cho cảnh báo.** Truyền điều kiện nhánh, miền giá trị, trạng thái null/taint/tài nguyên đến điểm bị báo; kiểm tra tính khả thi và quy tắc Java cụ thể.
9. **So sánh với kiểm thử và báo cáo công cụ.** Dùng test, log hoặc trace khi cần tái hiện; nếu báo cáo xuất hiện ở CI, giữ rule ID, source line, bytecode/method, artifact version và đường dữ liệu phục vụ review.

### Checklist tự rà soát một sơ đồ

| Câu hỏi | Kỳ vọng với ví dụ này |
| --- | --- |
| Nhánh `values == null` có đến `return` không? | **Không**: đường đó kết thúc bằng `throw`. |
| Khi mảng rỗng, có đi vào `B5` không? | **Không**: điều kiện `B4` sai ngay lần đầu. |
| Sau `continue`, có thực hiện `i++` không? | **Có**: `B6 → B9 → B4`. |
| Sau `break`, có thực hiện `i++` không? | **Không**: `B7 → B10`. |
| Các phần tử sau lần gặp `value > limit` có được đọc không? | **Không**: vòng lặp đã kết thúc. |
| Một lần chạy có đi qua cả `ExitNormal` lẫn `ExitException` không? | **Không**: hai kiểu kết thúc loại trừ nhau trên một lần gọi của phương thức này. |
| Nếu `sum` luôn được cộng số không âm, nó có nhất thiết không âm? | **Không**: `int` có thể tràn. |

## 14. Tự kiểm tra

**Câu 1.** Với mảng rỗng, đường đi từ `Entry` đến `ExitNormal` là gì?

**Trả lời:** `Entry → B1 (false) → B3 → B4 (false) → B10 → ExitNormal`. Không vào `B5` vì không có phần tử nào.

**Câu 2.** `continue` ở `L10` nên trỏ đến nút nào? Vì sao không trỏ thẳng `B5`?

**Trả lời:** Trỏ đến `B9` để thực hiện `i++` rồi mới kiểm tra điều kiện ở `B4`. Nếu trỏ thẳng `B5`, mô hình có thể đọc lặp cùng một phần tử và không phản ánh ngữ nghĩa `for`.

**Câu 3.** Nêu đường đi khiến phương thức trả `2` với `[2, 9, 1]`, `limit = 5`.

**Trả lời:** Lượt đầu đi `B6 (false) → B7 (false) → B8 → B9`, cộng `2`; lượt tiếp theo đi `B6 (false) → B7 (true) → B10`, thoát vòng bằng `break` và trả `2` mà không đọc phần tử `1` cuối.

**Câu 4.** Vì sao cùng dòng `L07` có thể xuất hiện ở ba vị trí khác nhau trên CFG?

**Trả lời:** Cú pháp `for` gồm phần khởi tạo chạy một lần, điều kiện được kiểm tra trước mỗi lượt và phần cập nhật chạy sau một lượt bình thường hoặc sau `continue`. Các hoạt động này được thực hiện ở thời điểm khác nhau.

**Câu 5.** Nếu CFG chứa đường qua hai điều kiện `x > 10` và `x < 0`, điều đó chứng minh đường thực thi khả thi không?

**Trả lời:** Không. CFG cấu trúc có thể biểu diễn chuỗi cạnh, nhưng ràng buộc dữ liệu loại bỏ đường này do hai điều kiện không thể cùng đúng với một `int x`.

**Câu 6.** Cảnh báo `Possible null dereference` tại `values.length` có thể được kiểm tra bằng nút nào trong CFG minh họa?

**Trả lời:** Kiểm tra `B1` và các đường đến `B4`. Nhánh `values == null` đi tới `B2` và kết thúc bằng ngoại lệ; chỉ nhánh `values != null` mới đến `B4`.

**Câu 7.** Vì sao khi xem CFG bytecode, không nên dùng bytecode offset làm số dòng Java?

**Trả lời:** Offset đánh số instruction trong mảng bytecode của phương thức, còn dòng nguồn lấy từ metadata như `LineNumberTable`. Một dòng Java có thể sinh nhiều instruction và nhiều đoạn luồng điều khiển.

## Ghi nhớ

- **CFG biểu diễn các đường chuyển điều khiển** qua nhánh, vòng lặp và các điểm thoát, thường ở mức basic block.
- **Vẽ đúng `for` cần tách init, test và update**; `continue` đi qua update, còn `break` đi tới phần sau vòng.
- **Đối chiếu block với dòng nguồn** giúp truy vết cảnh báo, nhưng một dòng có thể tương ứng nhiều nút, đặc biệt sau khi biên dịch thành bytecode.
- **CFG khác với phân tích giá trị và tính khả thi:** phải kết hợp luồng dữ liệu, ngữ nghĩa kiểu Java và điều kiện nhánh để kết luận lỗi thật hoặc false positive.
- **Kiểm thử cung cấp bằng chứng cho các đường đã chạy**; coverage không thay thế chứng minh trên toàn bộ đầu vào. Trong IDE, build và CI, luôn đối chiếu cảnh báo với đúng source và artifact.
