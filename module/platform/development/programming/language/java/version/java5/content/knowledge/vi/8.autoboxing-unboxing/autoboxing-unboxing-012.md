# Chi phí cấp phát và unboxing trong vòng lặp

Trong Java, kiểu nguyên thủy như `int` lưu giá trị số trực tiếp, còn `Integer` là một kiểu tham chiếu bao bọc giá trị `int`. Từ Java 5, **autoboxing** cho phép chuyển `int` sang `Integer` một cách ngầm định; **unboxing** chuyển `Integer` về `int`. Tính năng này vẫn được dùng rộng rãi trong Java hiện đại, đặc biệt khi làm việc với generic collections như `List<Integer>` hoặc `Map<Integer, Long>`.

Trong vòng lặp chạy nhiều lần, một phép chuyển đổi trông vô hại có thể dẫn đến thao tác tạo đối tượng, truy cập bộ nhớ gián tiếp hoặc áp lực lên bộ gom rác (GC). Tuy nhiên, **không được mặc định rằng mỗi lần boxing đều cấp phát một đối tượng mới**: `Integer.valueOf` có cơ chế cache và JIT có thể loại bỏ một số cấp phát. Cần phân biệt thao tác được viết trong mã nguồn với chi phí thực sự sau khi JVM tối ưu.

**Phạm vi phiên bản:** autoboxing và unboxing có từ Java 5; một số API bổ trợ trong bài như `IntStream` (Java 8) và `List.of` (Java 9) được dùng để minh họa cách áp dụng kiến thức này trên Java hiện đại.

## 1. Nhận diện boxing và unboxing trong vòng lặp

Xét cách cộng các phần tử của một mảng `int[]`:

```java
int[] numbers = {10, 20, 30};

long sum = 0;
for (int number : numbers) {
    sum += number;
}
System.out.println(sum); // 60
```

Ở đây, cả `number` và biến tích lũy `sum` đều là kiểu nguyên thủy. Phép cộng không cần tạo `Integer` hoặc gọi `intValue()`.

Thay `sum` bằng `Integer` làm thay đổi các phép chuyển đổi ngầm định:

```java
int[] numbers = {10, 20, 30};

Integer sum = 0;
for (int number : numbers) {
    sum += number;
}
System.out.println(sum); // 60
```

Về mặt ngữ nghĩa, câu lệnh `sum += number` tương đương gần đúng với:

```java
Integer sum = Integer.valueOf(0); // boxing
for (int number : numbers) {
    int oldValue = sum.intValue();             // unboxing
    int newValue = oldValue + number;          // cộng int
    sum = Integer.valueOf(newValue);           // boxing trở lại
}
```

Chuỗi chuyển đổi lặp lại theo từng phần tử:

```text
Integer sum
    |
    | unboxing: intValue()
    v
  int + number
    |
    | boxing: Integer.valueOf(...)
    v
Integer sum (cho lần lặp kế tiếp)
```

Trong ví dụ ngắn, kết quả vẫn đúng và khác biệt thường không đáng kể. Trong đường xử lý hàng triệu bản ghi, kiểu của biến tích lũy có thể ảnh hưởng đến CPU, bộ nhớ và GC.

**Nguyên tắc thực hành:** nếu biến dùng để đếm, tính tổng hoặc cập nhật số học và không cần biểu diễn `null`, hãy ưu tiên `int`, `long`, `double` hoặc kiểu nguyên thủy tương ứng.

## 2. Chi phí nào có thể phát sinh?

| Thao tác | Điều xảy ra về mặt ngữ nghĩa | Tác động có thể có |
| --- | --- | --- |
| `int x = 10;` | Dùng giá trị nguyên thủy | Không cần đối tượng wrapper |
| `Integer x = 10;` | Boxing qua `Integer.valueOf(10)` | Thường lấy đối tượng trong cache; không kết luận có cấp phát mới |
| `Integer x = largeValue;` | Boxing qua `Integer.valueOf(largeValue)` | Có thể tạo wrapper nếu giá trị không được cache và JIT không loại bỏ cấp phát |
| `int x = boxedValue;` | Unboxing qua `intValue()` | Cần đọc giá trị từ wrapper; ném `NullPointerException` nếu tham chiếu bằng `null` |
| `boxedSum += x;` | Unboxing, cộng, boxing lại | Chuyển đổi lặp lại; có thể kéo theo cấp phát và GC |

### 2.1. Chi phí cấp phát và gom rác

Khi một giá trị được boxing thành đối tượng mới, JVM phải bố trí bộ nhớ cho đối tượng đó. Các wrapper tồn tại trong thời gian ngắn có thể tăng lưu lượng cấp phát và khiến GC phải xử lý nhiều đối tượng hơn. Tác động phụ thuộc vào tốc độ xử lý, bộ thu gom rác, cấu hình heap và khả năng tối ưu của JIT.

`Integer.valueOf(int)` bắt buộc cache ít nhất các giá trị từ **-128 đến 127** theo đặc tả Java; các triển khai có thể cache thêm. Vì vậy, vòng lặp dùng toàn các giá trị nhỏ có thể cho số liệu cấp phát rất khác với vòng lặp dùng giá trị lớn. Không nên dựa vào cache để thiết kế thuật toán hoặc đo hiệu năng.

JIT của JVM hiện đại cũng có thể thực hiện **escape analysis** và **scalar replacement** để loại bỏ những đối tượng không cần tồn tại độc lập. Chẳng hạn, `Integer` chỉ dùng làm biến trung gian nội bộ đôi khi được tối ưu thành các phép toán nguyên thủy. Nhưng đây là khả năng tối ưu theo ngữ cảnh, không phải bảo đảm của ngôn ngữ Java. Đối tượng được lưu vào collection, trả ra ngoài phạm vi đang tối ưu hoặc đi qua đoạn mã khó phân tích có thể vẫn cần cấp phát.

### 2.2. Chi phí truy cập bộ nhớ

Xét hai cấu trúc sau:

```java
int[] primitiveValues = {100, 200, 300};
Integer[] boxedValues = {100, 200, 300};
```

- `int[]` chứa trực tiếp các giá trị `int` trong cùng một mảng.
- `Integer[]` chứa các **tham chiếu** đến `Integer`; các đối tượng wrapper thường nằm ở vị trí bộ nhớ riêng.

Khi duyệt tuần tự, `int[]` thường có lợi thế về mức sử dụng bộ nhớ và tính liên tục của dữ liệu. `Integer[]` có thể tạo nhiều lần truy cập gián tiếp, giảm hiệu quả cache CPU. Kích thước chính xác của đối tượng, tham chiếu và mảng phụ thuộc JVM, căn chỉnh bộ nhớ và cấu hình compressed references, vì thế không nên ấn định một con số byte cho mọi hệ thống.

### 2.3. Unboxing không đồng nghĩa với cấp phát

Bản thân phép `Integer -> int` **không tạo wrapper mới**. Chi phí chính là lấy giá trị, khả năng truy cập gián tiếp và kiểm tra `null`. Chi phí cấp phát trong vòng lặp thường đến từ việc **boxing lại**, tạo phần tử wrapper hoặc xây dựng cấu trúc lưu trữ đối tượng.

Ví dụ:

```java
List<Integer> values = List.of(10, 20, 30);
long total = 0;

for (int value : values) { // mỗi phần tử Integer được unbox sang int
    total += value;        // total vẫn là long nguyên thủy
}
```

Vòng lặp này có unboxing trên mỗi phần tử nhưng không boxing biến tích lũy. Những đối tượng `Integer` trong `values` đã được tạo trước khi bắt đầu duyệt.

## 3. Những bẫy thường gặp

### 3.1. Dùng wrapper làm biến đếm hoặc biến tổng

```java
// Không phù hợp cho vòng lặp tính toán lớn:
Integer count = 0;
for (int i = 0; i < 1_000_000; i++) {
    count++; // unbox -> cộng -> box
}

// Phù hợp hơn:
int countPrimitive = 0;
for (int i = 0; i < 1_000_000; i++) {
    countPrimitive++;
}
```

Lỗi thiết kế ở đây là wrapper không đem lại lợi ích: biến đếm không cần `null`, cũng không cần đi qua API nhận `Integer` trong mỗi lần lặp.

### 3.2. Unboxing giá trị `null`

```java
List<Integer> values = new ArrayList<>();
values.add(3);
values.add(null);
values.add(5);

int total = 0;
for (int value : values) {
    total += value; // NullPointerException tại phần tử null
}
```

Việc khai báo `int value` buộc JVM unbox từng phần tử `Integer`. Khi cần xử lý `null`, hãy nêu rõ quy tắc nghiệp vụ:

```java
long total = 0;
for (Integer value : values) {
    if (value == null) {
        continue; // Chỉ dùng nếu nghiệp vụ cho phép bỏ qua giá trị thiếu
    }
    total += value; // unbox sau khi đã kiểm tra null
}
```

Nếu `null` là dữ liệu sai, lựa chọn phù hợp hơn là từ chối đầu vào hoặc báo lỗi có thông điệp rõ ràng thay vì âm thầm bỏ qua.

### 3.3. Boxing lặp lại khi đưa số vào collection

```java
List<Integer> ids = new ArrayList<>();
for (int id = 0; id < 100_000; id++) {
    ids.add(id); // int -> Integer để lưu vào List<Integer>
}
```

`List<Integer>` bắt buộc chứa tham chiếu vì generic type của Java hiện nay không chấp nhận `List<int>`. Do đó, khi cần lưu từng giá trị vào `List<Integer>`, boxing là một phần của cấu trúc dữ liệu, không thể loại bỏ chỉ bằng cách đổi biến `id` thành kiểu `int`.

Nếu nhu cầu là xử lý tuần tự các số mà không cần giữ collection, có thể dùng `int[]` hoặc luồng nguyên thủy:

```java
long sum = IntStream.range(0, 100_000)
        .asLongStream()
        .sum();
```

`IntStream` là API Java hiện đại hỗ trợ thao tác với `int` mà không cần boxing từng phần tử. Tuy nhiên, bản thân Stream vẫn có chi phí điều phối; vòng `for` đơn giản có thể nhanh hơn trong một số trường hợp. Chọn dựa trên mức độ rõ ràng và dữ liệu đo được.

### 3.4. Dùng phép toán wrapper mà quên nguy cơ tràn số

```java
Integer total = 0;
for (int value : numbers) {
    total += value; // phép cộng thực hiện trên int, vẫn có thể overflow
}
```

`Integer` không làm tăng miền giá trị so với `int`. Nếu tổng có thể vượt giới hạn `int`, nên dùng `long` ngay cho biến tích lũy:

```java
long total = 0L;
for (int value : numbers) {
    total += value;
}
```

Nếu cần phát hiện tràn `long`, dùng `Math.addExact` khi phù hợp với yêu cầu xử lý lỗi.

## 4. Tối ưu vòng lặp theo nhu cầu dữ liệu

| Trường hợp | Cách tiếp cận nên cân nhắc | Lưu ý |
| --- | --- | --- |
| Tính tổng hoặc đếm từ `int[]` | `int`/`long` cho biến tích lũy | Không boxing lại trên mỗi bước |
| Duyệt `List<Integer>` đã có | `for (Integer value : list)` và unbox khi cần | Kiểm tra `null` theo hợp đồng dữ liệu |
| Xử lý nhiều số nguyên liên tiếp | `int[]`, `IntStream` | Tránh tạo `List<Integer>` trung gian nếu không cần |
| Giao tiếp với API dùng generic collection | Giữ `List<Integer>` hoặc `Map<Integer, ...>` ở ranh giới API | Chi phí wrapper có thể là cần thiết |
| Cộng dồn nhiều khóa bằng `Map<Integer, Long>` | Cân nhắc cách tổ chức dữ liệu và tần suất cập nhật | `merge`, `compute` có thể liên quan boxing/unboxing; đo trước khi tối ưu |
| Dữ liệu có trạng thái “không có giá trị” | Dùng wrapper khi `null` mang ý nghĩa rõ ràng | Không thay tùy tiện bằng 0 |

Một mẫu thiết kế thường hiệu quả là **giữ dữ liệu nguyên thủy trong phần tính toán dày đặc và boxing tại ranh giới API thật sự cần wrapper**.

Ví dụ chuyển từ `List<Integer>` sang tổng nguyên thủy:

```java
List<Integer> values = List.of(12, 24, 36);

// Vòng lặp rõ ràng, không boxing biến total:
long total = 0L;
for (Integer value : values) {
    total += value; // một lần unboxing cho mỗi phần tử
}

// Cách diễn đạt bằng Stream, cũng unbox dữ liệu ở đầu pipeline:
long streamTotal = values.stream()
        .mapToLong(Integer::longValue)
        .sum();
```

Hai cách đều tính tổng là `72` với danh sách không chứa `null`. Việc `mapToLong` chuyển pipeline sang luồng nguyên thủy giúp các phép tính sau đó dùng `long`. Không nên tuyên bố cách viết Stream luôn nhanh hơn hoặc luôn chậm hơn vòng `for`.

## 5. Đo đúng chi phí bằng JMH

Đo hiệu năng trên JVM cần xét khởi động JIT, loại bỏ mã không được dùng, tính đại diện của dữ liệu và nhiễu từ GC. Một vòng `System.nanoTime()` chạy một lần thường không đủ tin cậy. **JMH (Java Microbenchmark Harness)** hỗ trợ warmup, đo lặp lại, fork JVM và profiler.

Ví dụ sau so sánh hai cặp: (1) biến tích lũy `int` với `Integer` trên cùng `int[]`; (2) đọc `int[]` với `Integer[]` bằng cùng biến tích lũy `long`. Dữ liệu được chuẩn bị trước thời gian đo:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
public class BoxingLoopBenchmark {
    @Param({"10000"})
    public int size;

    private int[] primitiveValues;
    private Integer[] boxedValues;

    @Setup(Level.Trial)
    public void setup() {
        primitiveValues = new int[size];
        boxedValues = new Integer[size];
        for (int i = 0; i < size; i++) {
            int value = i % 1_000;
            primitiveValues[i] = value;
            boxedValues[i] = value;
        }
    }

    @Benchmark
    public int primitiveAccumulator() {
        int sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public int boxedAccumulator() {
        Integer sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long primitiveArrayRead() {
        long sum = 0;
        for (int value : primitiveValues) {
            sum += value;
        }
        return sum;
    }

    @Benchmark
    public long boxedArrayRead() {
        long sum = 0;
        for (Integer value : boxedValues) {
            sum += value;
        }
        return sum;
    }
}
```

Đây là mã ví dụ dùng thư viện JMH; cần khai báo dependency và cấu hình runner JMH của dự án để thực thi. Có thể dùng profiler GC của JMH (ví dụ tùy chọn `-prof gc`) để quan sát số byte cấp phát trên mỗi lần gọi benchmark, bên cạnh thời gian trung bình.

Khi diễn giải kết quả, cần chú ý:

1. **`primitiveAccumulator` so với `boxedAccumulator`:** nếu JIT loại bỏ wrapper trung gian, kết quả có thể gần nhau; nếu wrapper cần tồn tại, thời gian và allocation có thể tăng.
2. **`primitiveArrayRead` so với `boxedArrayRead`:** khác biệt gồm cả truy cập gián tiếp, vị trí dữ liệu trong bộ nhớ và unboxing; không thể quy toàn bộ chênh lệch cho riêng lệnh `intValue()`.
3. **Dữ liệu benchmark đã tồn tại:** chi phí tạo `Integer[]` trong `setup()` không nằm trong thời gian đo của `boxedArrayRead`. Nếu ứng dụng thực tế phải tạo danh sách wrapper cho mỗi request, cần benchmark cả giai đoạn chuẩn bị dữ liệu.
4. **Kết quả phụ thuộc môi trường:** phiên bản JDK/JVM, kiến trúc CPU, chế độ GC, kích thước dữ liệu và mẫu giá trị đều có thể thay đổi kết luận.

Tránh tối ưu bằng cách thay tất cả wrapper thành primitive mà không xét API hoặc ý nghĩa `null`; hãy xác định vòng lặp nóng bằng profiling, tối ưu đúng chỗ và đo lại trong tải thực tế.

## 6. Tình huống thực hành

Một dịch vụ nhận các mã số hợp lệ từ nguồn dữ liệu, cần tính tổng nhiều lần mỗi giây. Mã ban đầu:

```java
public static Integer calculateTotal(int[] codes) {
    Integer total = 0;
    for (int code : codes) {
        total += code;
    }
    return total;
}
```

Mã cải tiến khi tổng có thể lớn hơn giới hạn `int` và giao diện nghiệp vụ cho phép trả về `long`:

```java
public static long calculateTotal(int[] codes) {
    long total = 0L;
    for (int code : codes) {
        total += code;
    }
    return total;
}
```

Phiên bản mới dùng một biến tích lũy nguyên thủy, tránh chuỗi unboxing/boxing ở từng lần lặp và tăng miền giá trị của tổng. Đây là một thay đổi **kiểu trả về của API**, nên ở mã sản phẩm phải kiểm tra các caller và hợp đồng tương thích trước khi áp dụng.

Tự kiểm tra:

1. Vì sao `for (int x : listOfInteger)` có unboxing nhưng không nhất thiết tạo `Integer` mới?
2. Trong biểu thức `Integer total = 0; total += 200;`, thao tác nào là unboxing và thao tác nào là boxing?
3. Vì sao không thể kết luận số đối tượng được tạo ra chỉ bằng cách đếm số lần `Integer.valueOf` trong mã nguồn?
4. Khi nào nên giữ `List<Integer>` dù `int[]` thường tiết kiệm bộ nhớ hơn?

**Đáp án gợi ý:** (1) lấy giá trị nguyên thủy từ wrapper hiện có; (2) `intValue()` trước phép cộng, `valueOf(...)` sau phép cộng; (3) do cache và tối ưu JIT; (4) khi hợp đồng API, thao tác collection hoặc ý nghĩa dữ liệu thực sự đòi hỏi kiểu tham chiếu.

## Ghi nhớ

- Boxing trong vòng lặp **có thể** làm tăng cấp phát và GC; unboxing tự nó không tạo đối tượng mới nhưng có thể gây `NullPointerException` và truy cập dữ liệu gián tiếp.
- Dùng kiểu nguyên thủy cho biến tích lũy, biến đếm và dữ liệu tính toán dày đặc khi không cần `null`.
- `List<Integer>` và `Integer[]` mang đặc điểm bộ nhớ khác `int[]`; ưu tiên thiết kế dữ liệu thích hợp trước khi tối ưu vi mô.
- Cache của `Integer.valueOf` và tối ưu JIT khiến chi phí thực tế thay đổi; dùng profiler và JMH để xác nhận giả thuyết.
