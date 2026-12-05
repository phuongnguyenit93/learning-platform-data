# Phân biệt so sánh nội dung mảng một chiều và mảng lồng nhau

## 1. Vì sao so sánh hai mảng dễ cho kết quả bất ngờ?

Trong Java, mảng là đối tượng, nhưng **mảng không ghi đè `equals()` và `hashCode()` để so sánh nội dung**. Vì vậy, hai mảng khác nhau nhưng chứa các phần tử giống nhau vẫn không bằng nhau khi gọi `equals()` trực tiếp.

Java cung cấp lớp tiện ích `java.util.Arrays` để so sánh, tính mã băm và biểu diễn nội dung mảng. Cần chọn đúng phương thức:

- `Arrays.equals(...)` so sánh nội dung **một cấp**.
- `Arrays.deepEquals(...)` so sánh đệ quy nội dung **mảng lồng nhau**.
- `Arrays.hashCode(...)` và `Arrays.deepHashCode(...)` phải được chọn tương ứng với cách so sánh.
- `Arrays.toString(...)` và `Arrays.deepToString(...)` phục vụ hai mức hiển thị tương tự.

Những API này vẫn phù hợp trong Java hiện đại. Chúng đặc biệt quan trọng khi dùng mảng làm dữ liệu của value object, khóa trong `HashMap`, dữ liệu kiểm thử hoặc cấu trúc ma trận.

Sau bài học, bạn có thể:

- Phân biệt so sánh tham chiếu với so sánh nội dung.
- Chọn đúng overload `Arrays.equals` cho mảng primitive và mảng đối tượng.
- Giải thích vì sao `Arrays.equals` trên mảng hai chiều vẫn là so sánh nông.
- Dùng `Arrays.deepEquals` cho mảng lồng nhau, kể cả mảng primitive nằm bên trong.
- Giữ đúng hợp đồng `equals()`/`hashCode()` khi lớp chứa mảng.
- Chọn `toString`, `deepToString`, `mismatch` hoặc `compare` đúng mục đích.

## 2. equals() mặc định của mảng là so sánh tham chiếu

Mảng không có cách triển khai `equals()` riêng để so từng phần tử. Khi gọi `a.equals(b)`, phương thức kế thừa từ `Object` được dùng; hai mảng chỉ bằng nhau nếu chúng là **cùng một đối tượng**.

```java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};
int[] sameReference = first;

System.out.println(first == second);             // false
System.out.println(first.equals(second));        // false
System.out.println(first == sameReference);      // true
System.out.println(first.equals(sameReference)); // true
```

`==` và `equals()` ở đây đều kiểm tra hai biến có tham chiếu đến cùng mảng hay không. Chúng không so sánh lần lượt các số `1`, `2`, `3`.

`Objects.equals(first, second)` cũng không giải quyết vấn đề này: phương thức đó gọi `equals()` của đối tượng khi hai tham chiếu khác `null`; với mảng, kết quả vẫn là so sánh tham chiếu.

Muốn so sánh nội dung, cần dùng API phù hợp trong `Arrays`.

## 3. Mảng một chiều: dùng Arrays.equals

### 3.1. Mảng primitive

`Arrays.equals` có overload cho từng kiểu mảng primitive như `byte[]`, `short[]`, `int[]`, `long[]`, `char[]`, `float[]`, `double[]` và `boolean[]`.

```java
import java.util.Arrays;

int[] left = {10, 20, 30};
int[] right = {10, 20, 30};
int[] different = {10, 20, 31};

System.out.println(Arrays.equals(left, right));     // true
System.out.println(Arrays.equals(left, different)); // false
```

Phương thức so sánh độ dài và các giá trị ở từng vị trí. Hai mảng cùng nội dung, cùng thứ tự thì bằng nhau; chỉ cần một vị trí khác nhau hoặc độ dài khác nhau thì kết quả là `false`.

Không cần tự viết vòng lặp cho trường hợp thông thường. `Arrays.equals` diễn đạt trực tiếp ý định và tránh lỗi bỏ sót trường hợp biên.

### 3.2. Mảng đối tượng

Với `Object[]`, `Arrays.equals` so sánh từng cặp phần tử bằng ngữ nghĩa `Objects.equals`:

```java
import java.util.Arrays;

String[] first = {"Java", "Collections"};
String[] second = {"Java", "Collections"};
String[] third = {"Java", "Concurrency"};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(Arrays.equals(first, third));  // false
```

Với các phần tử không phải mảng, kết quả phụ thuộc vào `equals()` của chính phần tử. Ví dụ `String` định nghĩa `equals()` theo nội dung, nên hai chuỗi có cùng ký tự được xem là bằng nhau.

Nếu mảng chứa các đối tượng nghiệp vụ, hãy bảo đảm các lớp đó có hợp đồng `equals()` đúng với khái niệm bằng nhau của ứng dụng. `Arrays.equals` không thể tự suy ra rằng hai đối tượng có cùng một vài trường là bằng nhau.

### 3.3. Trường hợp phần tử là mảng

Đây là chỗ dễ nhầm nhất. Nếu một mảng đối tượng chứa một mảng khác, `Arrays.equals` vẫn chỉ so sánh **một cấp**:

```java
int[] row1 = {1, 2};
int[] row2 = {1, 2};

int[][] matrixA = {row1};
int[][] matrixB = {row2};

System.out.println(Arrays.equals(matrixA, matrixB)); // false
```

`int[][]` là mảng của các tham chiếu `int[]`. Khi gọi overload `Arrays.equals(Object[], Object[])`, hai phần tử ở vị trí 0 được so bằng `Objects.equals(row1, row2)`. Mà `row1` và `row2` là hai mảng khác đối tượng, nên chúng không bằng nhau theo `equals()` mặc định.

**Kết luận:** `Arrays.equals` đúng cho mảng một chiều có phần tử là giá trị hoặc đối tượng đã định nghĩa `equals()` phù hợp. Nó không tự đi sâu vào những mảng được chứa bên trong.

## 4. Mảng lồng nhau: dùng Arrays.deepEquals

`Arrays.deepEquals(Object[] a1, Object[] a2)` so sánh nội dung theo cách **đệ quy**. Khi gặp phần tử cũng là mảng, nó tiếp tục so sánh nội dung của mảng con; nếu phần tử không phải mảng, nó dùng `equals()` của phần tử đó.

```java
import java.util.Arrays;

int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

int[][] matrixC = {
    {1, 2},
    {3, 5}
};

System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
System.out.println(Arrays.deepEquals(matrixA, matrixC)); // false
```

`matrixA` và `matrixB` là hai đối tượng mảng ngoài khác nhau, từng hàng cũng là những mảng khác nhau. `deepEquals` đi xuống từng hàng và so sánh các giá trị primitive bên trong nên trả về `true`.

### 4.1. Mảng nhiều chiều có phần tử primitive vẫn dùng deepEquals được

Một điểm quan trọng: `int[]` là mảng primitive một chiều, không thể truyền trực tiếp vào `deepEquals`, vì chữ ký phương thức nhận `Object[]`. Nhưng `int[][]` là một `Object[]`: mỗi phần tử của nó là một đối tượng `int[]`.

```java
int[] oneDimensionalA = {1, 2};
int[] oneDimensionalB = {1, 2};

// Arrays.deepEquals(oneDimensionalA, oneDimensionalB);
// Không biên dịch: int[] không phải Object[].

System.out.println(Arrays.equals(
        oneDimensionalA, oneDimensionalB)); // true

int[][] twoDimensionalA = {{1, 2}};
int[][] twoDimensionalB = {{1, 2}};

System.out.println(Arrays.deepEquals(
        twoDimensionalA, twoDimensionalB)); // true
```

Quy tắc chọn phương thức:

| Kiểu dữ liệu | So sánh nội dung phù hợp |
| --- | --- |
| `int[]`, `double[]`, `boolean[]`... | `Arrays.equals(a, b)` |
| `String[]`, `Integer[]`, `Object[]` một cấp | `Arrays.equals(a, b)` |
| `int[][]`, `String[][]`, `Object[][]` | `Arrays.deepEquals(a, b)` |
| `Object[]` chứa các mảng con, kể cả mảng primitive | `Arrays.deepEquals(a, b)` |

### 4.2. Mảng lồng nhau có độ sâu khác nhau

`deepEquals` so sánh cấu trúc tại từng vị trí, không chỉ so tổng số phần tử:

```java
Object[] first = {
    new int[] {1, 2},
    new Object[] {"A", new long[] {3L, 4L}}
};

Object[] second = {
    new int[] {1, 2},
    new Object[] {"A", new long[] {3L, 4L}}
};

Object[] differentShape = {
    new int[] {1, 2},
    new Object[] {"A", new int[] {3, 4}}
};

System.out.println(Arrays.deepEquals(first, second)); // true
System.out.println(Arrays.deepEquals(first, differentShape)); // false
```

Ở vị trí sâu nhất, `long[]` và `int[]` là hai kiểu mảng primitive khác nhau; `deepEquals` không xem chúng là cùng nội dung chỉ vì các số có vẻ giống nhau.

### 4.3. Phần tử không phải mảng vẫn dùng equals

Đệ quy chỉ tiếp tục khi phần tử là một mảng. Với phần tử là đối tượng thông thường, `deepEquals` vẫn dựa trên `equals()`:

```java
record UserId(String value) {}

Object[] a = {new UserId("u-10"), new int[] {1, 2}};
Object[] b = {new UserId("u-10"), new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
```

Ví dụ dùng `record` (Java 16+); `record` sinh `equals()` và `hashCode()` dựa trên thành phần record. Với một lớp thông thường, cần tự định nghĩa hai phương thức nếu muốn so sánh theo giá trị.

## 5. Null và các trường hợp biên

Các phương thức so sánh của `Arrays` có quy tắc rõ ràng khi đối số là `null`:

| Đối số | Kết quả |
| --- | --- |
| Cả hai mảng cùng `null` | `true` |
| Một mảng `null`, một mảng không `null` | `false` |
| Cả hai mảng rỗng cùng loại | `true` |
| Hai mảng có độ dài khác nhau | `false` |
| Có ít nhất một cặp phần tử không bằng nhau | `false` |

Ví dụ:

```java
int[] noValuesA = {};
int[] noValuesB = {};

System.out.println(Arrays.equals((int[]) null, (int[]) null)); // true
System.out.println(Arrays.equals(null, noValuesA)); // false
System.out.println(Arrays.equals(noValuesA, noValuesB)); // true

String[][] emptyA = {};
String[][] emptyB = {};
System.out.println(Arrays.deepEquals(emptyA, emptyB)); // true
```

`null` ở đây là **tham chiếu mảng**. Một mảng có thể không `null` nhưng chứa phần tử `null`; phần tử đó được so sánh theo quy tắc `Objects.equals` và vẫn được xử lý an toàn:

```java
String[] a = {"Java", null};
String[] b = {"Java", null};
String[] c = {"Java", "null"};

System.out.println(Arrays.equals(a, b)); // true
System.out.println(Arrays.equals(a, c)); // false
```

Với mảng lồng nhau, một hàng con có thể là `null`; `deepEquals` cũng xử lý hai hàng cùng `null` là bằng nhau và một hàng `null` với một hàng khác `null` là không bằng nhau.

## 6. Hash code: phải đồng bộ với cách so sánh

Nếu mảng được dùng bên trong lớp có `equals()`, lớp đó cũng phải định nghĩa `hashCode()` tương thích:

> Nếu hai đối tượng bằng nhau theo `equals()`, chúng bắt buộc phải có cùng `hashCode()`.

Vì vậy:

- Dùng `Arrays.equals` cho nội dung một cấp thì dùng `Arrays.hashCode`.
- Dùng `Arrays.deepEquals` cho nội dung lồng nhau thì dùng `Arrays.deepHashCode`.

Ví dụ mảng một chiều:

```java
import java.util.Arrays;

int[] a = {1, 2, 3};
int[] b = {1, 2, 3};

System.out.println(Arrays.equals(a, b)); // true
System.out.println(Arrays.hashCode(a) == Arrays.hashCode(b)); // true
```

Ví dụ mảng lồng nhau:

```java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // true
System.out.println(
        Arrays.deepHashCode(a) == Arrays.deepHashCode(b)); // true
```

Nếu dùng `Arrays.deepEquals` nhưng lại dùng `Arrays.hashCode` cho mảng lồng nhau, hai đối tượng có thể bằng nhau nhưng mã băm không được tính theo cùng cấu trúc. Điều này phá vỡ hợp đồng của `HashMap` và `HashSet`.

### 6.1. Value object chứa mảng hai chiều

Ví dụ một lớp biểu diễn ma trận số nguyên:

```java
import java.util.Arrays;
import java.util.Objects;

final class MatrixKey {
    private final int[][] values;

    MatrixKey(int[][] source) {
        Objects.requireNonNull(source, "source");
        this.values = new int[source.length][];

        // Sao chép cả mảng ngoài và từng hàng để tránh chia sẻ hàng con.
        for (int i = 0; i < source.length; i++) {
            this.values[i] =
                    source[i] == null ? null : source[i].clone();
        }
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof MatrixKey)) {
            return false;
        }
        MatrixKey that = (MatrixKey) other;
        return Arrays.deepEquals(this.values, that.values);
    }

    @Override
    public int hashCode() {
        return Arrays.deepHashCode(values);
    }
}
```

Lớp này dùng bản sao phòng thủ ở constructor, gồm cả từng hàng, để dữ liệu dùng làm khóa không bị thay đổi thông qua mảng đầu vào. Nếu cung cấp getter trả về mảng nội bộ, caller vẫn có thể sửa dữ liệu; nên tiếp tục trả bản sao sâu hoặc cung cấp các thao tác đọc giá trị riêng.

Tại sao cần quan tâm? `HashMap` chọn bucket dựa trên `hashCode()` khi thêm khóa. Nếu nội dung mảng làm thay đổi mã băm sau khi khóa đã được đưa vào map, việc tìm lại khóa có thể thất bại. Khóa dùng trong hash-based collection nên bất biến theo những trường tham gia `equals()` và `hashCode()`.

## 7. Hiển thị nội dung: toString và deepToString

`Arrays.toString` hiển thị các phần tử ở một cấp. Nếu phần tử là mảng, nó gọi cách biểu diễn mặc định của đối tượng mảng con, thường có dạng như `[I@...` hoặc `[Ljava.lang.String;@...`, không phải nội dung thực.

```java
int[] row = {1, 2};
int[][] matrix = {{1, 2}, {3, 4}};

System.out.println(Arrays.toString(row)); // [1, 2]
System.out.println(Arrays.toString(matrix));
// Các phần tử hàng hiển thị dạng định danh mảng, không phải nội dung hàng.

System.out.println(Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

Quy tắc tương ứng:

| Mục đích | Một cấp | Đệ quy cho mảng lồng nhau |
| --- | --- | --- |
| So sánh bằng | `Arrays.equals` | `Arrays.deepEquals` |
| Tính hash | `Arrays.hashCode` | `Arrays.deepHashCode` |
| Hiển thị | `Arrays.toString` | `Arrays.deepToString` |

`deepToString` rất hữu ích khi log hoặc kiểm tra dữ liệu ma trận, nhưng log không thay thế phép so sánh. Hai chuỗi hiển thị giống nhau không nhất thiết là hợp đồng `equals()` của các đối tượng bên trong giống nhau nếu phần tử là đối tượng tự định nghĩa.

## 8. Khi cần biết vị trí khác nhau: Arrays.mismatch

Từ Java 9, `Arrays.mismatch` giúp tìm vị trí đầu tiên mà hai mảng khác nhau. Nó trả về:

- `-1` nếu hai mảng bằng nhau theo phép so sánh một cấp tương ứng.
- Chỉ số đầu tiên có phần tử khác nhau.
- Nếu một mảng là tiền tố của mảng kia, chỉ số bằng độ dài của mảng ngắn hơn.

```java
import java.util.Arrays;

int[] expected = {10, 20, 30, 40};
int[] actual = {10, 20, 35, 40};
int[] prefix = {10, 20};

System.out.println(Arrays.mismatch(expected, actual)); // 2
System.out.println(Arrays.mismatch(expected, prefix)); // 2
System.out.println(Arrays.mismatch(expected, expected.clone())); // -1
```

Với mảng đối tượng lồng nhau, `mismatch(Object[], Object[])` so sánh phần tử ở cấp ngoài theo `equals()` của chúng; nó **không thay thế `deepEquals` để so sánh đệ quy**. Ví dụ hai hàng `int[]` khác đối tượng vẫn được xem là mismatch tại vị trí hàng đó.

Nếu cần so sánh nội dung lồng nhau và chỉ cần kết quả đúng/sai, dùng `deepEquals`. Nếu cần vị trí khác nhau bên trong từng hàng, hãy duyệt từng hàng và gọi overload `mismatch` tương ứng trên mảng con.

## 9. So sánh bằng và so sánh thứ tự là hai nhu cầu khác nhau

`equals` trả lời câu hỏi “hai mảng có cùng nội dung theo quy tắc đã chọn không?”. `compare` trả lời “mảng nào đứng trước theo thứ tự từ điển?”.

Từ Java 9, `Arrays.compare` cung cấp phép so sánh thứ tự cho các kiểu mảng được hỗ trợ. Ví dụ:

```java
int[] a = {1, 2, 9};
int[] b = {1, 3, 0};

System.out.println(Arrays.equals(a, b)); // false
System.out.println(Arrays.compare(a, b) < 0); // true
```

`compare` so sánh từ trái sang phải; tại vị trí khác nhau đầu tiên, kết quả xác định mảng nhỏ hơn/lớn hơn theo thứ tự phần tử. Nếu phần chung giống nhau nhưng độ dài khác, mảng ngắn hơn đứng trước. `compareUnsigned` có biến thể cho các kiểu số nguyên cần so sánh không dấu.

Không dùng `compare` chỉ để kiểm tra bằng nhau khi `equals` thể hiện ý định rõ hơn. Với mảng lồng nhau, cũng không giả định `Arrays.compare(Object[], Object[])` tự đệ quy vào các mảng con; cần comparator hoặc logic lồng nhau phù hợp với hợp đồng dữ liệu.

## 10. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Dùng `a.equals(b)` cho hai mảng cùng nội dung | Mảng kế thừa `Object.equals`, so sánh tham chiếu | Dùng `Arrays.equals` hoặc `Arrays.deepEquals` |
| Dùng `Arrays.equals` cho `int[][]` và mong so sánh từng số | Overload object array chỉ so sánh các hàng con một cấp | Dùng `Arrays.deepEquals` |
| Gọi `Arrays.deepEquals` trực tiếp cho `int[]` | `int[]` không phải `Object[]` | Dùng `Arrays.equals` cho mảng primitive một chiều |
| Dùng `Arrays.hashCode` cho dữ liệu so bằng `deepEquals` | Hash nông không theo cấu trúc lồng nhau | Dùng `Arrays.deepHashCode` |
| Dùng `Arrays.toString` để log ma trận | Hàng con hiển thị định danh mảng | Dùng `Arrays.deepToString` |
| Tưởng các kiểu mảng primitive khác nhau có thể so trực tiếp như cùng kiểu | Các kiểu mảng primitive khác nhau là các kiểu khác nhau | Chuyển đổi dữ liệu rõ ràng nếu nghiệp vụ yêu cầu |
| Dùng mảng mutable làm khóa `HashMap` rồi thay nội dung | `hashCode` thay đổi sau khi thêm khóa | Dùng bản sao bất biến hoặc không sửa nội dung |
| Nghĩ `deepEquals` so sánh mọi object theo các trường | Phần tử không phải mảng vẫn dùng `equals()` | Định nghĩa `equals()` đúng cho kiểu phần tử |

Với cấu trúc mảng có tham chiếu vòng lặp (ví dụ một mảng object chứa chính nó, trực tiếp hoặc gián tiếp), không nên mặc định `deepEquals` và `deepHashCode` là các thuật toán đồ thị tổng quát có phát hiện chu trình. Việc đệ quy trên cấu trúc vòng có thể không kết thúc bình thường. Nếu ứng dụng cần so sánh đồ thị đối tượng có chu trình, phải thiết kế thuật toán có theo dõi cặp đối tượng đã thăm.

## 11. Bài tập tự kiểm tra

### Bài 1: Mảng một chiều

```java
int[] a = {2, 4, 6};
int[] b = {2, 4, 6};
System.out.println(a.equals(b));
System.out.println(Arrays.equals(a, b));
```

**Đáp án:** Dòng đầu `false` vì hai tham chiếu khác nhau. Dòng sau `true` vì `Arrays.equals` so sánh từng giá trị.

### Bài 2: Mảng hai chiều

```java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};
System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
```

**Đáp án:** Dòng đầu `false` vì các hàng con là các mảng khác đối tượng. Dòng sau `true` vì `deepEquals` so sánh đệ quy các giá trị trong từng hàng.

### Bài 3: Chọn hash code

Một lớp dùng `Arrays.deepEquals(matrixA, matrixB)` trong `equals()`. Nên dùng `Arrays.hashCode(matrix)` hay `Arrays.deepHashCode(matrix)` trong `hashCode()`?

**Đáp án:** Dùng `Arrays.deepHashCode`. Hai phương thức phải xét dữ liệu ở cùng mức sâu để duy trì hợp đồng bằng nhau và mã băm.

### Bài 4: Mảng lồng nhau và phần tử object

```java
Object[] a = {new String[] {"x", "y"}};
Object[] b = {new String[] {"x", "y"}};
```

Phương thức nào cho kết quả so sánh nội dung hai chuỗi con?

**Đáp án:** `Arrays.deepEquals(a, b)`. `Arrays.equals(a, b)` chỉ so sánh hai mảng `String[]` con bằng `equals()` mặc định của mảng, tức so sánh tham chiếu.

### Bài 5: Vị trí khác nhau

```java
int[] a = {5, 6, 7, 8};
int[] b = {5, 6, 9, 8};
System.out.println(Arrays.mismatch(a, b));
```

**Đáp án:** In `2`, vì chỉ số đầu tiên có giá trị khác nhau là 2. API `mismatch` có từ Java 9.

### Bài 6: Value object

Một lớp `GridKey` chứa `String[][] cells`. Hãy nêu cặp phương thức cần dùng để so sánh và tính mã băm theo toàn bộ nội dung các hàng.

**Đáp án:** `Arrays.deepEquals(cells, that.cells)` trong `equals()` và `Arrays.deepHashCode(cells)` trong `hashCode()`. Nếu dùng đối tượng này làm khóa trong hash-based collection, cần bảo đảm nội dung mảng không bị thay đổi sau khi tạo khóa, ví dụ sao chép sâu khi nhận dữ liệu và không để lộ mảng nội bộ.

## 12. Tài liệu đối chiếu

- [Java SE 25 API — Arrays](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): `equals`, `deepEquals`, `hashCode`, `deepHashCode`, `toString`, `deepToString`, `mismatch` và `compare`.
- [Java SE 25 API — Object.equals](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object)): hợp đồng `equals()` mặc định.
- [Java SE 25 API — Objects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Objects.html): `equals` và `deepEquals` khi xử lý tham chiếu tổng quát.
- [Java Language Specification — Arrays](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html): kiểu mảng, mảng nhiều chiều và quan hệ kiểu.

**Ghi nhớ:** Mảng một chiều dùng `Arrays.equals`; mảng lồng nhau dùng `Arrays.deepEquals`. Nếu lớp dùng mảng trong `equals()`, hãy dùng cặp hash tương ứng (`hashCode` hoặc `deepHashCode`) và bảo vệ dữ liệu khỏi thay đổi ngoài ý muốn. `toString`/`deepToString` dành cho hiển thị, còn `mismatch`/`compare` phục vụ các nhu cầu so sánh vị trí hoặc thứ tự riêng.
