# Giới hạn kiểm tra chỉ mục và tối ưu vòng lặp của JIT

Trong **Java**, truy cập mảng bằng `array[index]` có một cam kết quan trọng: chỉ số phải thuộc đoạn từ `0` đến `array.length - 1`. Nếu chỉ số không hợp lệ, chương trình nhận ngoại lệ `ArrayIndexOutOfBoundsException`, thay vì được phép đọc hoặc ghi tùy ý ra ngoài vùng nhớ như một số lỗi lập trình ở môi trường dùng con trỏ không được kiểm soát. Cam kết này hỗ trợ tính an toàn bộ nhớ của Java, nhưng đồng thời đặt ra câu hỏi hiệu năng: khi một vòng lặp xử lý hàng triệu phần tử, **JVM có phải thực hiện một phép kiểm tra chỉ mục ở mọi iteration hay không?**

Câu trả lời là **không nhất thiết**. Trình biên dịch đúng lúc chạy (*Just-In-Time compiler*, **JIT**) có thể phân tích vòng lặp, chứng minh một hoặc nhiều phép truy cập luôn hợp lệ và loại bỏ những kiểm tra máy dư thừa, trong khi **vẫn giữ nguyên hành vi Java quan sát được**. Kỹ thuật này thường được gọi là **Range Check Elimination (RCE)** hoặc **Bounds Check Elimination (BCE)**. Nó có liên hệ với việc hoist phép kiểm tra ra ngoài vòng lặp, nhận diện biến quy nạp, bóc tách iteration đầu/cuối và những tối ưu vòng lặp khác.

Bài thuộc chương **Java và JVM** của lộ trình **Data Oriented Programming (DOP)**. Ta sẽ bắt đầu từ hợp đồng mảng, phân tích những mẫu vòng lặp JIT có khả năng tối ưu, nhận biết trường hợp khó chứng minh an toàn và liên hệ tới cách bố trí dữ liệu, tính cục bộ, xử lý theo lô, ECS và SIMD. Mục tiêu không phải “tắt kiểm tra an toàn”, mà là **viết phép biến đổi dữ liệu đơn giản, đúng hợp đồng, để JVM có cơ hội tối ưu**, rồi đo kết quả thực tế.

> **Nguyên tắc:** Kiểm tra chỉ mục là một phần ngữ nghĩa Java. JIT chỉ được loại bỏ kiểm tra trong mã máy khi việc đó không làm mất ngoại lệ cần thiết hoặc thay đổi hành vi đúng của chương trình. Viết vòng lặp dễ phân tích thường tốt hơn việc cố tự thay các kiểm tra bằng những phép tính hoặc thủ thuật không an toàn.

## 1. Hợp đồng chỉ mục mảng của Java

Với một mảng `int[] values`, điều kiện hợp lệ của chỉ số `i` là:

```text
0 <= i && i < values.length

Ví dụ values.length = 4:
    i = 0, 1, 2, 3   -> hợp lệ
    i = -1, 4, 5     -> ngoài phạm vi
```

Trong Java, độ dài của **một đối tượng mảng cụ thể** không thay đổi sau khi tạo. Nội dung các phần tử có thể thay đổi, nhưng không có thao tác biến một `int[4]` thành chính đối tượng đó với độ dài 5. Vì vậy, `values.length` là một cận tự nhiên để JIT suy luận an toàn. Nếu biến tham chiếu `values` được gán sang mảng khác, đó lại là một đối tượng khác với độ dài riêng.

Các tình huống cần phân biệt:

| Trường hợp | Hành vi Java | Bài học |
|---|---|---|
| `values[0]`, mảng có ít nhất một phần tử | Đọc phần tử đầu. | Chỉ số trong phạm vi. |
| `values[values.length]` | Ném `ArrayIndexOutOfBoundsException`. | Cận trên **không được bao gồm**. |
| `values[-1]` | Ném `ArrayIndexOutOfBoundsException`. | Cận dưới là 0. |
| `values[0]`, `values.length == 0` | Ném `ArrayIndexOutOfBoundsException`. | Mảng rỗng không có phần tử 0. |
| `values.length` khi `values == null` | Ném `NullPointerException`. | Kiểm tra null khác kiểm tra phạm vi. |
| `values[i] = 7` khi i không hợp lệ | Ném ngoại lệ, không thực hiện ghi ngoài mảng. | Quy tắc áp dụng cả đọc và ghi. |

Khi biên dịch mã Java thành bytecode, truy cập mảng được biểu diễn bằng các lệnh phù hợp với kiểu phần tử, chẳng hạn `iaload` và `iastore` cho `int[]`. Ngữ nghĩa JVM của các lệnh này bao gồm yêu cầu kiểm tra tham chiếu và phạm vi. Tuy nhiên, **bytecode thể hiện nghĩa của thao tác**, không phải một cam kết rằng mã máy do JIT tạo ra sẽ chứa một nhánh kiểm tra riêng cho từng lần truy cập.

## 2. Ví dụ Java có thể chạy: duyệt hết mảng, đọc lát cắt và ghi kết quả

Đoạn chương trình sau sử dụng **Java 17+** và chỉ dùng thư viện chuẩn. Nó minh họa ba kiểu vòng lặp thông dụng với hợp đồng chỉ mục rõ ràng.

```java
import java.util.Arrays;
import java.util.Objects;

public final class BoundsCheckLesson {
    private BoundsCheckLesson() {}

    // Toàn bộ chỉ số i nằm trong [0, values.length).
    static long sumAll(int[] values) {
        Objects.requireNonNull(values, "values");
        long total = 0;
        for (int i = 0; i < values.length; i++) {
            total += values[i];
        }
        return total;
    }

    // Chỉ đọc từ from, gồm size phần tử.
    static long sumSlice(int[] values, int from, int size) {
        Objects.requireNonNull(values, "values");
        Objects.checkFromIndexSize(from, size, values.length);

        // Phép cộng an toàn sau khi range đã được xác thực.
        int end = from + size;
        long total = 0;
        for (int i = from; i < end; i++) {
            total += values[i];
        }
        return total;
    }

    // source và target phải có cùng số phần tử.
    static void addBias(int[] source, int[] target, int bias) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(target, "target");
        if (source.length != target.length) {
            throw new IllegalArgumentException("Array lengths differ");
        }
        for (int i = 0; i < source.length; i++) {
            target[i] = source[i] + bias;
        }
    }

    public static void main(String[] args) {
        int[] values = {3, 5, 7, 11};
        System.out.println(sumAll(values));       // 26
        System.out.println(sumSlice(values, 1, 2)); // 12

        int[] result = new int[values.length];
        addBias(values, result, 2);
        System.out.println(Arrays.toString(result)); // [5, 7, 9, 13]

        try {
            sumSlice(values, 3, 2);
        } catch (IndexOutOfBoundsException expected) {
            System.out.println("Invalid slice rejected");
        }
    }
}
```

Có thể lưu riêng ví dụ này thành `BoundsCheckLesson.java` trong môi trường học tập rồi chạy:

```text
javac BoundsCheckLesson.java
java BoundsCheckLesson
```

Ở `sumAll`, cận `i < values.length` đi cùng cách tăng `i++` tạo một mẫu rất dễ phân tích. Ở `sumSlice`, `Objects.checkFromIndexSize(from, size, values.length)` (có từ Java 9) xác minh lát cắt trước vòng lặp. Ở `addBias`, kiểm tra kích thước đích trước khi duyệt giúp bảo đảm hai mảng có cùng miền chỉ số.

**Hai lưu ý:** `target` có thể chính là `source`; ví dụ `addBias` vẫn đúng vì mỗi iteration chỉ dùng và cập nhật cùng chỉ số i. Phép cộng `int` trong ví dụ tuân theo ngữ nghĩa tràn số nguyên của Java; nếu hợp đồng nghiệp vụ cấm tràn, cần kiểm tra miền, dùng kiểu rộng hơn hoặc `Math.addExact()` theo yêu cầu.

## 3. Từ mã nguồn đến JIT: tối ưu xảy ra lúc nào?

Thông thường, mã Java được biên dịch thành bytecode trước. Khi ứng dụng chạy, JVM có thể ban đầu **thông dịch** một phương thức, thu thập thông tin sử dụng, rồi biên dịch những đoạn mã đủ “nóng” bằng JIT. Trên nhiều cấu hình HotSpot, cơ chế **tiered compilation** sử dụng các mức biên dịch khác nhau (ví dụ C1, C2); tên và chính sách cụ thể phụ thuộc JVM, phiên bản và cấu hình.

```mermaid
flowchart TD
    A[Mã Java] --> B[Bytecode JVM]
    B --> C[Thực thi và thu thập thông tin]
    C --> D{Đoạn mã đủ nóng?}
    D -->|Chưa| E[Tiếp tục thực thi theo cơ chế hiện tại]
    D -->|Có| F[JIT phân tích kiểu, vòng lặp, phạm vi]
    F --> G[Kiểm tra khả năng loại bounds check]
    G --> H[Mã máy tối ưu + bảo đảm fallback/deopt khi cần]
```

JIT có thể thực hiện các tối ưu như **inlining**, **loop unrolling**, **loop peeling**, **loop unswitching**, **range-check elimination**, **loop predication** và trong trường hợp phù hợp là **auto-vectorization**. Đây là các khả năng của compiler, **không phải bảo đảm mọi phiên bản HotSpot sẽ áp dụng mọi tối ưu cho mọi vòng lặp**.

Một chương trình thử nghiệm chạy vòng lặp đúng một lần có thể chưa đi qua đường mã máy đã tối ưu. JVM cũng có thể sử dụng **On-Stack Replacement (OSR)** để chuyển một vòng lặp đang chạy lâu sang mã đã biên dịch. Khi giả định tối ưu không còn đúng, JVM có thể **deoptimize** và quay về cơ chế thực thi khác để giữ ngữ nghĩa Java.

Hệ quả quan trọng khi đọc benchmark: **thời gian khởi động lạnh và thông lượng sau warm-up là hai câu hỏi khác nhau**. Đừng so sánh hai phương án chỉ từ một lần gọi `System.nanoTime()` trong `main`.

## 4. Vì sao vòng lặp theo `array.length` dễ loại kiểm tra dư thừa?

Xét vòng lặp quen thuộc:

```java
long total = 0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
```

Ta có thể lập luận về chỉ số như sau:

1. **Khởi tạo:** `i = 0`, nên i không âm.
2. **Điều kiện:** phần thân chỉ chạy khi `i < values.length`.
3. **Bước tăng:** `i++` tạo chuỗi chỉ số tăng đều.
4. **Độ dài ổn định:** `values.length` không thay đổi đối với cùng một đối tượng mảng.

Nếu mảng không null và điều kiện được đánh giá đúng trước mỗi iteration, mọi lần truy cập `values[i]` đều ở trong phạm vi. JIT có thể nhận diện i là **biến quy nạp** (*induction variable*) và chứng minh bounds check của `values[i]` dư thừa trong đường chạy được tối ưu.

```text
Mảng values có length = 4

 i     i < 4?    Có truy cập values[i]?
 0      true             values[0]
 1      true             values[1]
 2      true             values[2]
 3      true             values[3]
 4      false            không truy cập
```

Điều kiện vòng lặp đã **giới hạn chính xác** miền truy cập, nên thêm một phép `if (i >= 0 && i < values.length)` trong phần thân thường không giúp an toàn hơn. Nó có thể tạo kiểm tra lặp lại ở mã nguồn mà compiler phải phân tích, và làm code dài hơn. Nhưng cũng không nên khẳng định JIT chắc chắn loại mọi phép kiểm tra: điều đó phụ thuộc biểu thức chỉ số, aliasing, compiler và mục tiêu tối ưu.

### Loại kiểm tra chứ không phải loại bảo vệ

Nói “JIT xóa kiểm tra” dễ gây hiểu nhầm. Đúng hơn là **nó chứng minh một kiểm tra không thể thất bại trên đường thực thi nhất định**, nên không cần phát lệnh máy kiểm tra lại. Nếu có đường khác có thể truy cập sai chỉ số, JIT phải giữ kiểm tra thích hợp, tách đường chạy hoặc dùng một cơ chế hợp lệ khác để vẫn ném ngoại lệ theo ngữ nghĩa Java.

## 5. Cận do người gọi truyền: phải xác minh trước khi duyệt

Vòng lặp sau không có điều kiện nào đảm bảo `end <= values.length`:

```java
static long sumPrefixUnchecked(int[] values, int end) {
    long total = 0;
    for (int i = 0; i < end; i++) {
        total += values[i];
    }
    return total;
}
```

Nếu `end` lớn hơn độ dài mảng, ở một iteration nào đó sẽ xuất hiện `ArrayIndexOutOfBoundsException`. Nếu `end < 0`, vòng lặp có thể trả 0 mà không báo lỗi, dù hợp đồng đầu vào mong muốn cấm giới hạn âm. JVM **không được tùy tiện cho rằng tham số `end` luôn hợp lệ**.

Một API có hợp đồng rõ thường xác minh tham số ở ranh giới:

```java
static long sumPrefix(int[] values, int end) {
    Objects.requireNonNull(values, "values");
    Objects.checkFromToIndex(0, end, values.length);

    long total = 0;
    for (int i = 0; i < end; i++) {
        total += values[i];
    }
    return total;
}
```

`Objects.checkFromToIndex(0, end, values.length)` bảo đảm `0 <= end <= values.length`, do đó thân vòng lặp chỉ truy cập vùng hợp lệ. Compiler **có thể** tận dụng tiền điều kiện này để tạo đường chạy được tối ưu hơn. Tuy nhiên, phép kiểm tra đầu vào có mục đích chính là **định nghĩa và bảo vệ hợp đồng**, không phải một bảo đảm rằng mã máy sẽ luôn ít lệnh hơn.

**Thời điểm và loại ngoại lệ cũng là hành vi quan sát được.** Việc chủ động từ chối một `end` sai ngay đầu phương thức có thể khác việc để vòng lặp chạy một phần rồi ném `ArrayIndexOutOfBoundsException`: ngoại lệ có thể xảy ra sớm hơn và có thể là lớp `IndexOutOfBoundsException` tổng quát. Nếu phần thân có I/O, callback hoặc tác dụng phụ, thay đổi này càng đáng chú ý. Chỉ áp dụng kiểm tra sớm khi nó phù hợp hợp đồng API mà bạn muốn định nghĩa.

## 6. Cạm bẫy `from + size`: tràn số nguyên và lát cắt

Một lỗi hay gặp khi xử lý theo lô là dùng tổng chỉ số và số lượng chưa được xác minh:

```java
// Không nên coi biểu thức này là kiểm tra an toàn đầy đủ:
if (from >= 0 && size >= 0 && from + size <= values.length) {
    // ...
}
```

Trong Java, phép cộng `int` thông thường có thể **tràn và quay vòng**. Hai số không âm rất lớn có thể tạo `from + size` âm, làm điều kiện `<= values.length` đúng sai lệch. Nếu sau đó dùng tổng đã tràn như cận, chương trình có thể xử lý sai hoặc bỏ qua dữ liệu.

Để xác thực lát cắt `[from, from + size)` một cách an toàn, có thể dùng:

```java
Objects.requireNonNull(values, "values");
Objects.checkFromIndexSize(from, size, values.length);
int end = from + size; // Lúc này phép cộng nằm trong miền hợp lệ.
```

Hoặc, nếu muốn viết kiểm tra tường minh mà không gây tràn:

```java
if (from < 0 || size < 0 || from > values.length ||
    size > values.length - from) {
    throw new IndexOutOfBoundsException("Invalid slice");
}
int end = from + size;
```

Đây là một mẫu đặc biệt quan trọng trong **batch processing**: một `offset`, `length`, `limit` sai có thể khiến toàn bộ vòng lặp đọc không đúng hoặc làm thay đổi cách phân trang. Phương án kiểm tra bằng hiệu `values.length - from` chỉ an toàn vì đã xác minh `from` không âm và không lớn hơn độ dài mảng trước đó.

### Những biên cần kiểm thử

| `from` | `size` | Kết quả theo hợp đồng lát cắt |
|---:|---:|---|
| `0` | `0` | Hợp lệ, lát cắt rỗng. |
| `0` | `values.length` | Hợp lệ, toàn bộ mảng. |
| `values.length` | `0` | Hợp lệ, lát cắt rỗng ở cuối. |
| `values.length` | `1` | Không hợp lệ. |
| `-1` | `1` | Không hợp lệ. |
| `1` | `-1` | Không hợp lệ. |
| `Integer.MAX_VALUE` | `Integer.MAX_VALUE` | Không hợp lệ với mảng thông thường; không được để phép cộng tràn đánh lừa kiểm tra. |

## 7. Off-by-one, bước nhảy và biểu thức chỉ số phức tạp

**Off-by-one** là lỗi rất phổ biến:

```java
// Sai: khi i == values.length, truy cập vượt cận trên.
for (int i = 0; i <= values.length; i++) {
    consume(values[i]);
}

// Đúng với phép duyệt toàn mảng.
for (int i = 0; i < values.length; i++) {
    consume(values[i]);
}
```

Không phải mọi vòng lặp dùng `< values.length` đều an toàn với *mọi* biểu thức chỉ số bên trong:

```java
// Vòng lặp i hợp lệ nhưng values[i + 1] không hợp lệ ở phần tử cuối.
for (int i = 0; i < values.length; i++) {
    consume(values[i + 1]);
}

// Vùng chỉ số phù hợp cho i+1.
for (int i = 0; i + 1 < values.length; i++) {
    consume(values[i + 1]);
}
```

Mẫu thứ hai dùng `i + 1` trong điều kiện; với `i` tăng từ 0 và không vượt quá độ dài của một mảng thực tế, biểu thức này nằm trong miền an toàn của `int`. Khi bước tăng lớn, chỉ số được nhân với hệ số hoặc tính qua nhiều biến, cần đánh giá riêng khả năng tràn và giới hạn thật của dữ liệu.

Ví dụ, với `for (int i = start; i < end; i += step)`, nếu `step` do người gọi cung cấp, chương trình phải kiểm tra `step > 0` và cân nhắc tràn khi tăng. Nếu `i += step` vượt `Integer.MAX_VALUE` rồi quay thành số âm, điều kiện `i < end` có thể tiếp tục đúng và tạo iteration không mong muốn. Khi thuật toán phức tạp, dùng kiểu rộng hơn cho bộ đếm trung gian, điều kiện dừng tránh tràn hoặc chia vùng thành các lát cắt đã kiểm tra sẽ an toàn và dễ suy luận hơn.

**Điểm cần nhớ:** biến quy nạp đơn giản và cận gắn trực tiếp với mảng thường dễ để JIT phân tích hơn biểu thức lấy chỉ số từ nhiều phép toán, nhánh và tham số không được ràng buộc. Nhưng đó là gợi ý về **khả năng tối ưu**, không phải lý do để làm sai yêu cầu nghiệp vụ chỉ nhằm viết một vòng `for` đẹp.

## 8. Truy cập gián tiếp: kiểm tra chỉ số vẫn thường cần thiết

Xét vòng lặp **gather**: vị trí truy cập được đọc từ một mảng chỉ số khác.

```java
static long gatherSum(int[] values, int[] positions) {
    Objects.requireNonNull(values, "values");
    Objects.requireNonNull(positions, "positions");

    long total = 0;
    for (int i = 0; i < positions.length; i++) {
        total += values[positions[i]];
    }
    return total;
}
```

Trong vòng này, JIT có thể nhận thấy `i` thuộc phạm vi `positions`, nhưng **không thể chỉ từ cận i suy ra `positions[i]` nằm trong `[0, values.length)`**. Mảng chỉ số có thể chứa `-1`, số quá lớn hoặc giá trị thay đổi giữa các lần gọi. Vì vậy, phép truy cập `values[positions[i]]` có thể cần kiểm tra chỉ số ở runtime.

Việc tạo một lượt kiểm tra trước:

```java
for (int p : positions) {
    if (p < 0 || p >= values.length) {
        throw new IndexOutOfBoundsException("Invalid source index");
    }
}
```

giúp **xác thực hợp đồng của một tập chỉ số tại thời điểm kiểm tra**, nhưng không tự bảo đảm JIT sẽ bỏ kiểm tra trong lượt truy cập tiếp theo. Nó còn thêm một lượt duyệt. Nếu `positions` có thể bị một luồng khác sửa không đồng bộ, kiểm tra trước không chứng minh các giá trị sẽ giữ nguyên; cần **quyền sở hữu, snapshot bất biến hoặc đồng bộ** tương ứng. Runtime Java vẫn bảo vệ truy cập mảng khỏi vượt biên, nhưng bảo vệ bộ nhớ không có nghĩa dữ liệu nghiệp vụ được đọc nhất quán.

Với chỉ số phân bố ngẫu nhiên, ngay cả khi mọi chỉ số đều hợp lệ, **tính cục bộ bộ nhớ kém** có thể quan trọng hơn vài nhánh kiểm tra chỉ mục. Nếu workload cho phép, sắp xếp/gom các truy cập theo khóa hoặc thay đổi bố trí dữ liệu có thể mang lại lợi ích lớn hơn cố loại bounds checks.

## 9. Mảng hai chiều Java là mảng các mảng

Trong Java, `int[][] matrix` là **một mảng chứa tham chiếu tới các mảng `int[]` khác nhau**. Mỗi hàng có thể có độ dài riêng, thậm chí có hàng `null` nếu hợp đồng cho phép. Khác với ma trận phẳng một khối, biểu diễn này có nhiều tham chiếu, nhiều đối tượng mảng và các phép kiểm tra liên quan.

```java
int[][] matrix = {
    {1, 2, 3},
    {4, 5},
    {6, 7, 8, 9}
};

long total = 0;
for (int row = 0; row < matrix.length; row++) {
    int[] valuesInRow = matrix[row];
    for (int col = 0; col < valuesInRow.length; col++) {
        total += valuesInRow[col];
    }
}
System.out.println(total); // 45
```

Vòng lặp trên làm việc với các hàng có độ dài khác nhau. Việc lấy hàng ra thành biến cục bộ `valuesInRow` làm rõ phạm vi và có thể giúp compiler phân tích độ dài của hàng đang duyệt. Nhưng không nên khẳng định nó luôn nhanh hơn cách viết `matrix[row][col]`: JIT có thể tự nhận diện và tối ưu các phép tải lặp tùy phiên bản.

Nếu cần **lưới chữ nhật** với hàng triệu phần tử số và phép tính quét thường xuyên, có thể cân nhắc `int[]` phẳng với chỉ số `row * width + col`:

```java
static long sumFlatGrid(int[] cells, int width, int height) {
    Objects.requireNonNull(cells, "cells");
    if (width <= 0 || height < 0 ||
        (long) width * height != cells.length) {
        throw new IllegalArgumentException("Invalid grid dimensions");
    }

    long total = 0;
    for (int row = 0; row < height; row++) {
        int base = row * width;
        for (int col = 0; col < width; col++) {
            total += cells[base + col];
        }
    }
    return total;
}
```

Phép nhân kiểm tra kích thước dùng `(long) width * height` để **tránh tràn `int` trước khi xác minh**. Sau khi đã xác minh tích bằng `cells.length`, các biểu thức `row * width` và `base + col` của những iteration hợp lệ nằm trong phạm vi `int`; các chỉ số logic cũng thuộc mảng. Dù con người có thể chứng minh vậy, JIT không nhất thiết chứng minh và loại mọi bounds check với biểu thức hai vòng lặp này.

Nếu tác vụ chỉ cần **tổng mọi phần tử** và không cần tọa độ hàng/cột, vòng `for (int i = 0; i < cells.length; i++)` thường đơn giản hơn cả về mã và điều kiện tối ưu. Hãy chọn biểu diễn và phép duyệt theo **đường truy cập thật**, không biến việc phẳng hóa dữ liệu thành mục tiêu tự thân.

## 10. Quan hệ với AoS, SoA, AoSoA và tính cục bộ

Một mô phỏng có nhiều entity với tọa độ và vận tốc có thể lưu dữ liệu theo ba cách:

| Cách bố trí | Ý tưởng trên JVM | Ảnh hưởng tới đường vòng lặp |
|---|---|---|
| **AoS (Array of Structures)** | `Particle[]`, mỗi phần tử trỏ tới object chứa `x`, `y`, `vx`, `vy`. | Dễ đọc một entity đầy đủ; nhiều object/tham chiếu có thể làm truy cập phân tán và gây áp lực GC. |
| **SoA (Structure of Arrays)** | Các mảng nguyên thủy `float[] x`, `float[] y`, `float[] vx`, `float[] vy`. | Dễ duyệt dữ liệu số liên tiếp; cần giữ chiều dài/cùng chỉ số thuộc đúng entity. |
| **AoSoA (Array of Structures of Arrays)** | Chia entity thành block; trong mỗi block lưu các mảng ngắn theo trường. | Có thể xử lý theo tile, tối ưu cache/SIMD trong điều kiện phù hợp; cần xử lý lane chưa dùng. |

Với **SoA**, một phép cập nhật có thể có dạng:

```java
static void integrateX(float[] x, float[] vx, float dt) {
    Objects.requireNonNull(x, "x");
    Objects.requireNonNull(vx, "vx");
    if (x.length != vx.length) {
        throw new IllegalArgumentException("Column lengths differ");
    }
    for (int i = 0; i < x.length; i++) {
        x[i] += vx[i] * dt;
    }
}
```

`x.length == vx.length` bảo đảm hai cột có cùng miền chỉ số. Nhưng **cùng chiều dài chưa đủ để bảo đảm đúng dữ liệu**: phải giữ bất biến rằng `x[i]` và `vx[i]` thuộc cùng entity. Ngoài ra, việc cho `x == vx` có thể thay đổi ý nghĩa phép cập nhật so với hai cột độc lập; API nên quy định có cho phép cùng một mảng làm hai vai trò hay không.

JIT có thể kiểm tra/loại bounds checks và có thể vector hóa phép tính khi hợp lệ, nhưng hai tối ưu này **khác nhau**. Có thể loại kiểm tra chỉ mục mà không vector hóa do phụ thuộc dữ liệu, aliasing hoặc nhánh; cũng có thể phát sinh vector code với một số kiểm tra/đường dự phòng. **Tính cục bộ bộ nhớ** là một trục khác: mảng số nguyên thủy thường thuận lợi cho quét liên tục hơn graph object với nhiều truy cập gián tiếp, nhưng lợi ích thực tế vẫn phải đo.

Trong **ECS**, một Movement System có thể duyệt các component `Position` và `Velocity` theo batch. Nếu dữ liệu được lưu theo SoA/AoSoA, các phép tính và giới hạn chỉ số có thể rõ ràng hơn. Nhưng việc một system chỉ truy cập đúng tập component chưa tự bảo đảm vector hóa; đồng bộ giữa các system, thêm/xóa entity và bố trí chunk vẫn ảnh hưởng hiệu năng.

## 11. Phụ thuộc giữa iteration, aliasing và khả năng vector hóa

Xem một phép truy hồi tại chỗ:

```java
for (int i = 1; i < values.length; i++) {
    values[i] = values[i - 1] + 1;
}
```

Bounds check của `values[i]` và `values[i-1]` có thể dễ chứng minh hợp lệ, nhưng **iteration i phụ thuộc kết quả iteration i-1**. Đây là vấn đề **loop-carried dependence**; việc bỏ bounds check không xóa dependency. JVM phải giữ thứ tự phù hợp hoặc dùng một biến đổi tương đương đã được chứng minh đúng.

Nếu đổi sang một mảng đầu vào *snapshot* và mảng kết quả riêng:

```java
for (int i = 1; i < previous.length; i++) {
    next[i] = previous[i - 1] + 1;
}
```

và hợp đồng bảo đảm `next.length >= previous.length`, các iteration có thể độc lập về dữ liệu. Nhưng **thuật toán đã đổi**: mỗi `next[i]` đọc trạng thái trước, không phải kết quả mới của iteration trước. Chỉ dùng nếu nghiệp vụ cho phép. Nếu `next` và `previous` là **cùng một đối tượng mảng**, dependency tại chỗ vẫn tồn tại; hợp đồng cần ràng buộc aliasing.

Không như các lát bộ nhớ raw pointer trong C/C++, hai tham số Java kiểu `int[]` hoặc là **cùng một mảng**, hoặc là **hai đối tượng mảng riêng**; chúng không tạo ra những đoạn overlap lệch địa chỉ bằng cách cộng con trỏ như trong C. Tuy nhiên, `ByteBuffer` view/slice hay vùng nhớ ngoài heap có thể chia sẻ backing storage theo cách phức tạp hơn, và những API đó có quy tắc riêng.

Tương tự, một phép **reduction** như `sum += values[i]` có phụ thuộc trên biến tổng, nhưng compiler có thể tái cấu trúc thành nhiều bộ tích lũy nếu ngữ nghĩa số học cho phép. Với số thực dấu phẩy động, đổi thứ tự cộng có thể đổi kết quả do làm tròn; `Math.fma`, FMA phần cứng, vectorization và các chế độ số học cần được xem xét theo yêu cầu tái lập kết quả. Không thể khẳng định tối ưu vector nào cũng giữ từng bit khi thay thứ tự toán học.

## 12. Tối ưu vòng lặp khác: hoist, unroll, peel và unswitch

Bounds-check elimination thường xuất hiện cùng những biến đổi khác. Hiểu tên gọi giúp đọc báo cáo compiler mà không nhầm lẫn cơ chế:

| Tối ưu | Ý tưởng khái quát | Điều kiện/đánh đổi |
|---|---|---|
| **Loop invariant code motion / hoisting** | Đưa phép tính không đổi qua các iteration ra ngoài vòng. | Không được thay đổi thứ tự ngoại lệ hoặc tác dụng phụ có thể quan sát. |
| **Range-check elimination** | Bỏ bounds checks mà JIT đã chứng minh không thể thất bại. | Chỉ hợp lệ với các đường và điều kiện đã được chứng minh. |
| **Loop predication** | Biểu diễn một số điều kiện kiểm tra dưới dạng guard cho đường tối ưu. | Phải có fallback/deopt khi điều kiện không thỏa và bảo toàn ngữ nghĩa. |
| **Loop peeling** | Tách vài iteration đầu/cuối để phần thân chính có miền đơn giản hơn. | Tăng mã và điều khiển; lợi ích phụ thuộc workload. |
| **Loop unrolling** | Lặp nhiều phép xử lý cho một lần tăng biến đếm. | Giảm overhead vòng lặp nhưng có thể tăng kích thước mã/áp lực thanh ghi. |
| **Loop unswitching** | Tách đường lặp theo điều kiện bất biến. | Có thể tạo nhiều bản sao vòng lặp, tăng kích thước mã máy. |
| **Auto-vectorization** | Dùng một lệnh thao tác trên nhiều phần tử. | Cần dependency, kiểu dữ liệu, aliasing, truy cập và chi phí phù hợp. |

Ví dụ, một nhánh `if (applyBias)` không thay đổi trong vòng lặp có thể được JIT đặt ở ngoài hoặc tạo hai đường vòng lặp khác nhau. Tuy nhiên, khi vòng lặp có lệnh gọi hàm không inline được, truy cập dữ liệu gián tiếp hoặc nhiều nhánh thay đổi theo từng phần tử, compiler có thể không tối ưu theo cách mong muốn.

**Không nên “giúp JIT” bằng cách loại kiểm tra đầu vào nghiệp vụ hoặc thay thuật toán cho kết quả khác.** Thay vào đó, hãy viết kernel đơn giản, truyền phạm vi đã xác thực, hạn chế phụ thuộc trạng thái toàn cục và tách những tác vụ không liên quan khỏi vòng lặp nóng nếu việc đó cải thiện cả tính rõ ràng lẫn kết quả đo.

## 13. Không phải chỉ mục nào cũng là truy cập mảng nguyên thủy

Trong Java, biểu thức `list.get(i)` trên `List<Integer>` có hợp đồng kiểm tra chỉ mục của API danh sách, nhưng không đồng nghĩa với `int[]`:

- `ArrayList` có cấu trúc backing array và một trường `size`; có thể phát sinh gọi phương thức, kiểm tra hợp đồng của danh sách và boxing/unboxing tùy trường hợp. JIT **có thể inline** nhiều thao tác khi biết kiểu cụ thể, nhưng kết quả phụ thuộc đường thực thi.
- `LinkedList` truy cập theo chỉ số cần duyệt nút, không có cùng chi phí truy cập ngẫu nhiên với mảng.
- `IntStream` hoặc Stream API mang ngữ nghĩa pipeline; JVM có thể tối ưu/inlining một số tác vụ nhưng không bảo đảm tạo cùng mã máy với vòng lặp `for` trực tiếp.
- `ByteBuffer.get(index)` có quy tắc bounds check của buffer (`limit` và API), không hoàn toàn giống kiểm tra `array.length`.
- `System.arraycopy`, `Arrays.fill` và các thao tác thư viện chuẩn có thể được JVM tối ưu hoặc dùng intrinsic khi phù hợp; không cần tự viết vòng lặp phức tạp chỉ để giả định nó sẽ nhanh hơn.

Một lựa chọn quan trọng trong DOP là **biểu diễn vật lý có tương xứng với phép xử lý không**. Nếu một kernel chỉ tính toán trên hàng triệu giá trị `int`, `int[]` hoặc cấu trúc cột nguyên thủy có thể giảm boxing và truy cập gián tiếp so với danh sách object. Nếu ứng dụng chủ yếu xử lý vài phần tử và cần API linh hoạt, việc đổi toàn bộ mô hình để loại một vài bounds check có thể không đáng.

## 14. Đọc thông tin JIT và benchmark đúng cách

Một vòng lặp hợp lệ **có thể** được HotSpot tối ưu theo nhiều cách tùy phiên bản JDK, kiến trúc CPU, đặc điểm dữ liệu, mức nóng của phương thức và cờ JVM. Không thể xác nhận RCE chỉ bằng việc mã nguồn không chứa câu lệnh `if`.

Một số đường quan sát thường dùng:

1. **Thông tin biên dịch:** HotSpot thường hỗ trợ cờ như `-XX:+PrintCompilation` để theo dõi phương thức nào được biên dịch. Nó **không phải báo cáo chi tiết từng bounds check**.
2. **Log tối ưu hóa/diagnostics:** công cụ, cờ và định dạng thay đổi theo JVM và bản dựng; cần tra tài liệu của đúng phiên bản nếu muốn xem quyết định của compiler.
3. **Assembly/IR:** để xác nhận một bounds check đã thực sự bị loại hoặc một loop được vector hóa, đôi khi cần xem mã máy hoặc IR qua công cụ phù hợp. Việc không thấy một nhánh đơn lẻ chưa chắc chứng minh mọi đường kiểm tra đã biến mất; cần hiểu các guard, deoptimization và đường fallback.
4. **Benchmark với JMH:** Java Microbenchmark Harness giúp thực hiện warm-up, nhiều lần đo, fork và bảo vệ trước một số lỗi benchmark thường gặp. Nó là thư viện/công cụ bổ sung, không phải phần của JDK chuẩn.

Một checklist đo hợp lý:

| Câu hỏi đo | Cần kiểm soát |
|---|---|
| Vòng lặp nào có chi phí bounds check đáng kể? | Đo baseline, không đoán dựa trên số lần `[]` trong mã. |
| Mảng nhỏ và lớn có kết quả khác nhau? | Thử kích thước vừa cache và vượt cache, cùng phân bố dữ liệu. |
| JIT đã tối ưu chưa? | Warm-up, fork, bản JDK, VM và cờ biên dịch. |
| Phép tính có bị tối ưu bỏ hoàn toàn không? | Đảm bảo kết quả được benchmark framework tiêu thụ phù hợp. |
| Có đang so cùng công việc không? | Cùng input, số lần truy cập, kiểm tra hợp đồng và ngữ nghĩa ngoại lệ. |
| Thay đổi bố trí có thực sự tốt hơn? | Tính chi phí chuyển đổi AoS→SoA, cấp phát, GC và dữ liệu API đầu ra. |
| Đường nào bị giới hạn bởi RAM/cache? | Đo throughput, allocation, memory bandwidth/cache misses nếu có công cụ. |

**Ví dụ sai lệch khi đo:** so một phương thức đã warm-up với một phương thức chỉ chạy lần đầu; tạo mảng ngay trong phép đo ở một phiên bản nhưng không tạo ở phiên bản khác; bỏ kết quả làm JIT loại tính toán; hoặc dùng tập dữ liệu toàn số 0 khiến nhánh và cache khác thực tế. Những lỗi này thường lớn hơn tác động của một bounds check.

### Không đặt mục tiêu chỉ là “0 bounds checks”

Một vòng lặp có bounds checks vẫn có thể nhanh hơn phiên bản không kiểm tra nếu phần dữ liệu sau tối ưu có tính cục bộ tốt hơn, ít phép tính hơn hoặc ít cấp phát hơn. Ngược lại, việc bỏ kiểm tra thừa có thể không đáng kể khi chương trình chủ yếu chờ CSDL, đọc JSON hoặc gửi dữ liệu qua mạng. Trong một pipeline dữ liệu lớn, **đo thời gian đầu cuối và profile** quan trọng hơn săn đuổi một loại chỉ thị máy.

## 15. Kiểm thử tính đúng và an toàn khi tối ưu

Trước khi đổi vòng lặp để “dễ cho JIT”, cần thử những trường hợp thường làm hỏng điều kiện biên:

| Đầu vào/tình huống | Kết quả mong đợi |
|---|---|
| Mảng rỗng | `sumAll` trả 0; không truy cập phần tử 0. |
| Một phần tử | Đọc đúng phần tử, không vượt cận. |
| Slice `(0, 0)` hoặc `(length, 0)` | Trả tổng 0. |
| Slice cuối `(length - 1, 1)` với mảng không rỗng | Đọc đúng phần tử cuối. |
| Slice `(length, 1)` | Bị từ chối. |
| `from` hoặc `size` âm | Bị từ chối theo hợp đồng. |
| `from` và `size` rất lớn | Không tràn để lọt qua kiểm tra phạm vi. |
| Hai cột SoA khác chiều dài | Từ chối trước khi bắt đầu cập nhật. |
| Mảng chỉ số gather chứa giá trị ngoài phạm vi | Ném ngoại lệ thích hợp, không bỏ qua chỉ số sai. |
| Nhiều luồng sửa dữ liệu trong lúc đọc | Cần snapshot/đồng bộ phù hợp; bounds checks không bảo đảm tính nhất quán nghiệp vụ. |

Nếu một phép xử lý cho phép **đầu vào và đầu ra cùng mảng**, hãy kiểm thử riêng trường hợp ấy. Với `addBias`, đọc/ghi cùng chỉ số là hợp lệ; với truy hồi `values[i] = values[i-1] + 1`, đổi sang xử lý song song không bảo toàn kết quả. Nếu có dữ liệu từ nguồn ngoài, nên xác thực hợp đồng ở ranh giới nhận và giữ đường vòng lặp nóng chỉ đảm nhiệm phép biến đổi đã xác định.

Nên phân biệt **lỗi do thay đổi điều kiện biên** với **sai khác số học**. Mảng `float[]` hoặc `double[]` có thể gặp `NaN`, `Infinity` và sai số làm tròn nếu compiler/thuật toán đổi thứ tự tính. Kiểm thử theo dung sai chỉ hợp lệ khi hợp đồng cho phép; nếu cần kết quả giống từng bit, phải đánh giá riêng các biến đổi vector hóa/tổng hợp.

## 16. Quy trình áp dụng trong một tính năng DOP trên JVM

Một quy trình hợp lý khi gặp vòng lặp lớn là:

1. **Chốt hợp đồng dữ liệu:** kiểu số, miền giá trị, chiều dài, ý nghĩa của chỉ số, quyền sở hữu các mảng và chính sách ngoại lệ.
2. **Đơn giản hóa luồng xử lý:** tách parsing/I/O khỏi các phép biến đổi, xác định batch/slice và những trường dữ liệu thực sự cần.
3. **Viết vòng lặp rõ ràng:** ưu tiên biến quy nạp đơn giản với cận từ mảng hoặc phạm vi đã xác thực; không lồng phép tính chỉ số dễ tràn.
4. **Bảo vệ biên bên ngoài:** dùng `Objects.checkFromIndexSize`, điều kiện không tràn hoặc API dữ liệu phù hợp; phân biệt xác thực đầu vào với tối ưu máy.
5. **Xem xét biểu diễn:** nếu quét số liệu hàng loạt, cân nhắc `int[]`, `float[]`, SoA/AoSoA; nếu query theo khóa, chỉ mục có thể hữu ích hơn tinh chỉnh vòng lặp.
6. **Phân tích phụ thuộc:** kiểm tra các iteration có đọc/ghi chéo, mảng có alias hay không và có thể vector hóa theo hợp đồng không.
7. **Benchmark và kiểm thử:** xác nhận cùng kết quả, đúng ngoại lệ, có warm-up và đo bộ nhớ/cpu/end-to-end trên tải đại diện.
8. **Giữ phương án đơn giản nếu đã đạt mục tiêu:** không hy sinh khả năng bảo trì chỉ để suy đoán JIT sẽ sinh ít nhánh hơn.

## 17. Bài tập vận dụng

Một hệ thống học tập lưu hàng triệu giá trị thời gian học trong `int[] secondsSpent` và dùng `int[] lessonIndexes` để chọn các bài cần thống kê. API nhận một lát cắt `(from, size)`, sau đó tính tổng, số bài có thời gian lớn hơn ngưỡng và tổng theo chỉ số bài học.

1. Hãy viết hàm tính tổng cho một slice, kiểm tra `from`/`size` sao cho phép cộng không tràn. Những lát cắt rỗng nào phải hợp lệ?
2. Với vòng `for (int i=0; i<secondsSpent.length; i++)`, giải thích vì sao JIT có thể chứng minh `secondsSpent[i]` luôn trong phạm vi. Điều gì thay đổi nếu điều kiện là `i <= secondsSpent.length`?
3. Với vòng `secondsSpent[lessonIndexes[i]]`, vì sao cận của `i` không đủ chứng minh chỉ số truy cập mảng nguồn hợp lệ? Một lượt xác thực trước có chắc giúp JIT loại toàn bộ bounds checks không?
4. Nếu dùng `int[][]` để lưu điểm theo học viên, hãy nêu sự khác biệt giữa ma trận Java dạng jagged array và `int[]` phẳng; cần kiểm tra gì trước khi tính `row * width + col`?
5. Hai tham số `float[] x` và `float[] vx` có thể chính là cùng một array. Điều đó ảnh hưởng tới một kernel cập nhật tại chỗ thế nào? Giải thích khác biệt với phép overlap lệch địa chỉ của raw pointer trong C.
6. Một JMH benchmark cho thấy vòng `for` nhanh hơn `IntStream`. Bạn cần những dữ kiện nào trước khi kết luận điều đó đến từ bounds-check elimination, chứ không phải allocation, inlining, cache hay đặc điểm warm-up?
7. Khi một ECS chuyển từ `Particle[]` sang các mảng SoA, những bất biến chỉ số nào cần giữ để dữ liệu không bị ghép sai entity? Hãy mô tả cách so sánh toàn pipeline thay vì chỉ đếm lệnh kiểm tra chỉ mục.

**Ghi nhớ:** Java **luôn bảo toàn hợp đồng truy cập chỉ mục**, còn JIT có thể **loại những kiểm tra máy mà nó chứng minh là dư thừa**. Những vòng lặp với biến quy nạp đơn giản, cận gắn với `array.length` và phạm vi được xác thực rõ thường dễ tối ưu; chỉ số gián tiếp, phép tính dễ tràn, aliasing và phụ thuộc giữa các iteration tạo thêm khó khăn. Trong DOP, hãy đặt tính đúng và hợp đồng dữ liệu lên trước, chọn bố trí bộ nhớ theo thao tác, rồi dùng profile và benchmark JVM thực tế để đánh giá RCE, vector hóa và các tối ưu vòng lặp khác.
