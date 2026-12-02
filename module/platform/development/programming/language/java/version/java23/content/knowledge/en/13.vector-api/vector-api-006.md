# Nạp dữ liệu từ mảng và ghi kết quả về mảng

Vector API cho phép xử lý nhiều giá trị primitive trong một vector thay vì chỉ xử lý từng phần tử trong vòng lặp scalar. Khi làm việc với mảng, hai thao tác cơ bản là `fromArray()` để nạp các lane từ mảng vào vector và `intoArray()` để ghi lane của vector trở lại mảng. Kết hợp chúng với phép toán vector, ta có thể xây dựng các vòng lặp số học theo lô, chẳng hạn cộng hai mảng, nhân từng phần tử với hệ số hoặc chuẩn hóa dữ liệu.

Vector API giúp diễn đạt phép tính theo kiểu SIMD (Single Instruction, Multiple Data). JVM có thể biên dịch các phép toán vector thành chỉ thị vector phù hợp với CPU đang chạy. API không bảo đảm mọi chương trình sẽ nhanh hơn; cần đo trên dữ liệu và phần cứng thực tế.

## Trạng thái API và phiên bản

Vector API vẫn là incubator module, chưa phải API Java SE ổn định:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 16 | JEP 338 | Incubator lần đầu |
| Java 17 | JEP 414 | Incubator lần thứ hai |
| Java 18 | JEP 417 | Incubator lần thứ ba |
| Java 19 | JEP 426 | Incubator lần thứ tư |
| Java 20 | JEP 438 | Incubator lần thứ năm |
| Java 21 | JEP 448 | Incubator lần thứ sáu |
| Java 22 | JEP 460 | Incubator lần thứ bảy |
| Java 23 | JEP 469 | Incubator lần thứ tám |
| Java 24 | JEP 489 | Incubator lần thứ chín |
| Java 25 | JEP 508 | Incubator lần thứ mười |
| Java 26 | JEP 529 | Incubator lần thứ mười một |
| Java 27 | JEP 537 | Incubator lần thứ mười hai |

Tại ngày 29-11-2026, JDK 27 là bản GA mới nhất và Vector API vẫn nằm trong module `jdk.incubator.vector`. API incubator có thể thay đổi không tương thích hoặc bị loại bỏ trong phiên bản tương lai; không nên xem đây là API ổn định để phụ thuộc mà không có kế hoạch cập nhật.

JEP 548 đề xuất vòng incubator thứ mười ba cho JDK 28 và bổ sung vector cho kiểu `Float16`. Tại ngày 29-11-2026, JEP này mới ở trạng thái Candidate/Proposed to Target, chưa phải API đã được hoàn tất cho bản JDK 28 GA. Vì vậy, ví dụ trong bài bám theo Javadoc JDK 27.

Vector API là incubator module, không phải preview feature. Khi biên dịch và chạy cần thêm module bằng `--add-modules jdk.incubator.vector`; không cần `--enable-preview` chỉ vì dùng Vector API.

## Mô hình vector, lane và species

Một vector chứa nhiều giá trị cùng kiểu phần tử. Mỗi vị trí trong vector gọi là một *lane*. Ví dụ một `IntVector` có thể chứa nhiều giá trị `int`; phép cộng vector thực hiện phép cộng tương ứng giữa các lane.

`VectorSpecies<E>` mô tả hình dạng của vector: kiểu phần tử, số lane và shape. Thay vì giả định CPU luôn xử lý được 4, 8 hoặc 16 phần tử, hãy dùng species phù hợp với kiểu dữ liệu:

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Integer> SPECIES = IntVector.SPECIES_PREFERRED;
```

`SPECIES_PREFERRED` chọn shape được runtime ưu tiên trên nền tảng hiện tại. Số lane thực tế lấy bằng `SPECIES.length()`; không hard-code số lane để chương trình có thể thích ứng với các kiến trúc CPU khác nhau.

Ví dụ minh họa:

```text
Mảng đầu vào A:  [10, 20, 30, 40, 50, 60, ...]
Mảng đầu vào B:  [ 1,  2,  3,  4,  5,  6, ...]

fromArray(A)  -> lane [10, 20, 30, 40, ...]
fromArray(B)  -> lane [ 1,  2,  3,  4, ...]
add()         -> lane [11, 22, 33, 44, ...]
intoArray(C)  -> ghi [11, 22, 33, 44, ...] vào mảng kết quả
```

## Nạp vector từ mảng bằng `fromArray()`

Với `IntVector`, overload cơ bản có dạng:

```java
IntVector.fromArray(VectorSpecies<Integer> species, int[] array, int offset)
```

`offset` là chỉ số phần tử trong mảng, không phải byte offset. Với mỗi lane `n`, API nạp `array[offset + n]` vào lane `n` của vector.

```java
int[] values = {10, 20, 30, 40, 50, 60};
IntVector vector = IntVector.fromArray(SPECIES, values, 0);
```

Vector được nạp từ đầu mảng theo thứ tự lane. Nếu species có `L` lane, thao tác không mask cần vùng dữ liệu từ `offset` đến `offset + L - 1` nằm hoàn toàn trong mảng.

### Quy tắc kiểm tra biên

`fromArray(species, array, offset)` ném `IndexOutOfBoundsException` nếu bất kỳ lane nào yêu cầu một chỉ số ngoài mảng. Vì vậy, không thể gọi overload không mask ở phần cuối mảng khi số phần tử còn lại ít hơn số lane.

Ví dụ nếu vector có 8 lane nhưng chỉ còn 3 phần tử, lần nạp không mask tại offset đó sẽ vượt biên. Có hai cách xử lý phổ biến:

- Dùng `species.loopBound(length)` để chỉ chạy vector trên phần đủ lane, sau đó xử lý phần dư bằng vòng lặp scalar.
- Dùng overload có `VectorMask` để chỉ nạp các lane còn hợp lệ.

## Ghi vector về mảng bằng `intoArray()`

Sau khi tính toán, `intoArray()` ghi các lane vào một mảng đã tồn tại:

```java
vector.intoArray(int[] array, int offset)
```

Lane `n` được ghi vào `array[offset + n]`. Mảng đích phải có đủ chỗ cho tất cả lane; nếu không, API ném `IndexOutOfBoundsException`.

```java
int[] output = new int[SPECIES.length()];
vector.intoArray(output, 0);
```

Khác với `toArray()`, `intoArray()` ghi vào mảng mà ứng dụng truyền vào. `toArray()` tạo và trả về một mảng mới chứa lane của vector. Khi xử lý mảng lớn theo từng block, `intoArray()` thường phù hợp hơn vì ta có thể tái sử dụng mảng kết quả thay vì tạo một mảng mới cho mỗi block.

## Ví dụ đầy đủ: cộng hai mảng bằng vector

Giả sử cần tính `result[i] = left[i] + right[i]` cho hai mảng có cùng độ dài. Mỗi vòng lặp vector xử lý `SPECIES.length()` phần tử.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorSpecies;
import java.util.Objects;

public class VectorArrayAdd {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(int[] left, int[] right, int[] result) {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
        Objects.requireNonNull(result);

        int length = left.length;
        if (right.length != length || result.length != length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        int upperBound = SPECIES.loopBound(length);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            IntVector a = IntVector.fromArray(SPECIES, left, i);
            IntVector b = IntVector.fromArray(SPECIES, right, i);

            a.add(b).intoArray(result, i);
        }

        // Xử lý phần tử còn lại không đủ một vector.
        for (; i < length; i++) {
            result[i] = left[i] + right[i];
        }
    }

    public static void main(String[] args) {
        int[] left = {1, 2, 3, 4, 5, 6, 7, 8, 9};
        int[] right = {10, 20, 30, 40, 50, 60, 70, 80, 90};
        int[] result = new int[left.length];

        add(left, right, result);

        System.out.println(java.util.Arrays.toString(result));
    }
}
```

Kết quả:

```text
[11, 22, 33, 44, 55, 66, 77, 88, 99]
```

`SPECIES.loopBound(length)` trả về giới hạn lớn nhất không vượt quá `length` mà tại đó một vector đầy đủ vẫn nằm trong mảng. Nếu species có 4 lane và mảng có 9 phần tử, vector loop xử lý các offset `0` và `4`; scalar loop xử lý phần tử tại offset `8`.

### Tại sao cần `loopBound()`?

Không nên viết:

```java
for (int i = 0; i < array.length; i += SPECIES.length()) {
    IntVector v = IntVector.fromArray(SPECIES, array, i);
    // ...
}
```

Vòng lặp trên có thể nạp vượt biên ở block cuối khi số phần tử không chia hết cho số lane. `loopBound()` giúp xác định vùng có thể xử lý bằng vector không mask, còn phần dư được xử lý riêng.

## Xử lý phần dư bằng mask

Thay vì quay về scalar loop ở cuối, có thể dùng `VectorMask` để chỉ nạp và ghi những lane có chỉ số hợp lệ.

```java
import jdk.incubator.vector.IntVector;
import jdk.incubator.vector.VectorMask;
import jdk.incubator.vector.VectorSpecies;
import java.util.Objects;

public class VectorArrayAddMasked {
    private static final VectorSpecies<Integer> SPECIES =
            IntVector.SPECIES_PREFERRED;

    public static void add(int[] left, int[] right, int[] result) {
        Objects.requireNonNull(left);
        Objects.requireNonNull(right);
        Objects.requireNonNull(result);

        int length = left.length;
        if (right.length != length || result.length != length) {
            throw new IllegalArgumentException("Array lengths must match");
        }

        for (int i = 0; i < length; i += SPECIES.length()) {
            VectorMask<Integer> mask = SPECIES.indexInRange(i, length);

            IntVector a = IntVector.fromArray(SPECIES, left, i, mask);
            IntVector b = IntVector.fromArray(SPECIES, right, i, mask);

            a.add(b).intoArray(result, i, mask);
        }
    }
}
```

`SPECIES.indexInRange(i, length)` tạo mask bật những lane có chỉ số `i + laneIndex` nằm trong `[0, length)`. Với overload có mask:

- `fromArray(..., mask)` chỉ đọc các lane được bật; lane không bật được đặt về giá trị mặc định của kiểu phần tử, ở đây là `0`.
- `intoArray(..., mask)` chỉ ghi các lane được bật; vị trí tương ứng với lane không bật trong mảng đích được giữ nguyên.
- Kiểm tra biên chỉ áp dụng cho các lane đang bật trong mask.

Mask giúp tránh nhánh scalar cho phần dư. Tuy nhiên, không có một cách xử lý đuôi luôn nhanh hơn: `loopBound()` cộng scalar tail và masked tail nên được benchmark trên workload thực tế.

## Ví dụ khác: nhân từng phần tử với hệ số

Khi chỉ có một mảng đầu vào, có thể nạp vector, nhân với scalar rồi ghi vào mảng kết quả:

```java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

static final VectorSpecies<Float> FLOAT_SPECIES =
        FloatVector.SPECIES_PREFERRED;

static void scale(float[] input, float factor, float[] output) {
    if (output.length != input.length) {
        throw new IllegalArgumentException("Array lengths must match");
    }

    int upperBound = FLOAT_SPECIES.loopBound(input.length);
    int i = 0;

    for (; i < upperBound; i += FLOAT_SPECIES.length()) {
        FloatVector values = FloatVector.fromArray(FLOAT_SPECIES, input, i);
        values.mul(factor).intoArray(output, i);
    }

    for (; i < input.length; i++) {
        output[i] = input[i] * factor;
    }
}
```

Phép toán `mul(factor)` áp dụng hệ số cho tất cả lane. Cùng cách tổ chức có thể dùng cho chuẩn hóa, cộng offset, clamp theo ngưỡng hoặc các phép tính số học khác có thể biểu diễn bằng Vector API.

## Các overload nạp và ghi thường gặp

Ngoài dạng liên tục không mask và có mask, API còn có overload dùng index map để nạp hoặc ghi theo vị trí không liên tiếp:

| API | Công dụng |
|---|---|
| `IntVector.fromArray(species, array, offset)` | Nạp các lane liên tiếp từ mảng `int[]` |
| `IntVector.fromArray(species, array, offset, mask)` | Nạp các lane được bật trong mask |
| `IntVector.fromArray(species, array, offset, indexMap, mapOffset)` | Nạp theo các chỉ số tương đối trong index map (gather) |
| `IntVector.fromArray(species, array, offset, indexMap, mapOffset, mask)` | Gather có mask |
| `vector.intoArray(array, offset)` | Ghi lane liên tiếp vào mảng |
| `vector.intoArray(array, offset, mask)` | Ghi các lane được bật trong mask |
| `vector.intoArray(array, offset, indexMap, mapOffset)` | Ghi theo index map (scatter) |
| `vector.intoArray(array, offset, indexMap, mapOffset, mask)` | Scatter có mask |

Gather/scatter hữu ích khi dữ liệu nằm ở các vị trí không liên tiếp. Cần kiểm tra cả index map lẫn chỉ số đích: `offset + indexMap[mapOffset + lane]` phải hợp lệ với từng lane được truy cập. Với xử lý tuần tự trên mảng liên tục, overload cơ bản thường dễ đọc và dễ tối ưu hơn.

## Những lỗi thường gặp khi nạp và ghi mảng

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giả định vector luôn có số lane cố định | Sai trên CPU hoặc runtime khác | Dùng `SPECIES_PREFERRED` và `SPECIES.length()` |
| Nạp vector đầy đủ ở block cuối không đủ phần tử | `IndexOutOfBoundsException` | Dùng `loopBound()` hoặc masked load |
| Ghi vector đầy đủ vượt kích thước mảng đích | `IndexOutOfBoundsException` | Kiểm tra độ dài hoặc dùng mask |
| Nhầm `offset` là byte offset | Đọc/ghi sai vị trí | Offset của array API là chỉ số phần tử |
| Dùng species khác nhau cho các vector trong cùng phép toán | Không tương thích shape hoặc phát sinh lỗi | Dùng cùng species cho load, operation và store |
| Quên xử lý phần dư | Bỏ sót phần tử cuối | Scalar tail hoặc masked tail |
| Nghĩ `intoArray()` tạo mảng mới | Có thể ghi nhầm vào buffer không mong muốn | `intoArray()` ghi vào mảng truyền vào; `toArray()` tạo mảng mới |
| Cho rằng Vector API luôn nhanh hơn scalar | Có thể làm code phức tạp mà không tăng tốc | Benchmark và so sánh trên workload thật |
| Dùng Vector API mà quên thêm module | Không tìm thấy module/package khi compile hoặc runtime | Thêm `--add-modules jdk.incubator.vector` |

## Đánh giá hiệu năng đúng cách

Vector API có thể cải thiện throughput cho phép toán lặp trên lượng dữ liệu lớn, nhưng hiệu quả phụ thuộc vào:

- CPU có hỗ trợ instruction set vector nào và JVM có tận dụng được hay không.
- Số lượng dữ liệu đủ lớn để bù chi phí thiết lập vòng lặp và xử lý phần dư.
- Dữ liệu có liên tục, có locality tốt và ít phụ thuộc giữa các phần tử hay không.
- Phép toán có thể được vector hóa trực tiếp hay phải chuyển đổi kiểu/ghi nhớ bổ sung.
- Chi phí cấp phát, đọc/ghi bộ nhớ và băng thông memory có trở thành nút thắt hay không.

Hãy benchmark cả scalar và vector với dữ liệu đại diện, warmup JVM đầy đủ và dùng công cụ như JMH. Không kết luận từ một lần chạy ngắn hoặc chỉ dựa vào việc mã có dùng `IntVector`/`FloatVector`.

## Biên dịch và chạy

Trên JDK 27, Vector API là incubator module. Biên dịch và chạy ví dụ bằng cách thêm module ở cả hai bước:

```bash
javac --add-modules jdk.incubator.vector VectorArrayAdd.java
java --add-modules jdk.incubator.vector VectorArrayAdd
```

Compiler/runtime có thể hiển thị cảnh báo đang sử dụng incubator module. Đây là trạng thái dự kiến của API. Không cần `--enable-preview` cho Vector API.

Nếu dự án dùng module descriptor, khai báo dependency:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

## Tài liệu tham khảo

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537) — trạng thái Vector API trong JDK 27.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html) — thao tác vector, `toArray()` và `intoArray()`.
- [IntVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/IntVector.html) — `fromArray()` cho `int[]` và các overload mask/index map.
- [FloatVector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/FloatVector.html) — nạp và ghi dữ liệu `float[]`.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html) — species, preferred shape, lane count, `loopBound()` và `indexInRange()`.
- [VectorMask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorMask.html) — mask cho các thao tác vector.
- [JEP 548: Vector API (Thirteenth Incubator)](https://openjdk.org/jeps/548) — đề xuất vòng incubator tiếp theo cho JDK 28, bao gồm `Float16` vector.
