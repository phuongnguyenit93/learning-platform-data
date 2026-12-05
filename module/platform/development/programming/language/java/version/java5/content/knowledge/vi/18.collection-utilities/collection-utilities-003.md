# `Arrays.hashCode` và `Arrays.deepHashCode`

## 1. Vì sao cần hai cách tính hash cho mảng?

Trong Java, mảng là đối tượng nhưng **không triển khai so sánh nội dung như các collection thông thường**. Hai mảng có cùng phần tử vẫn không tự động được xem là bằng nhau khi dùng `equals()`; mặc định chúng kế thừa hành vi định danh từ `Object`. Lớp tiện ích `java.util.Arrays` cung cấp các phương thức để so sánh và tính hash dựa trên nội dung mảng.

Hai phương thức có tên gần nhau nhưng phục vụ hai cấu trúc khác nhau:

- `Arrays.hashCode(...)` tính hash cho **các phần tử ở một cấp**. Nếu một phần tử lại là mảng, phần tử mảng con được xử lý như một đối tượng thông thường.
- `Arrays.deepHashCode(Object[])` tính hash **đệ quy** cho mảng lồng nhau, bao gồm cả mảng primitive nằm bên trong một mảng tham chiếu.

Hai API này vẫn được dùng trong Java hiện đại khi xây dựng `equals()`/`hashCode()` cho kiểu dữ liệu có trường là mảng, so sánh cấu trúc dữ liệu lồng nhau hoặc kiểm thử dữ liệu.

Sau bài này, bạn có thể:

- Chọn đúng `hashCode` nông hay sâu dựa trên cấu trúc mảng.
- Phân biệt mảng primitive, mảng tham chiếu và mảng nhiều chiều khi gọi overload.
- Kết hợp `Arrays.hashCode` với `Arrays.equals`, và `Arrays.deepHashCode` với `Arrays.deepEquals`.
- Xử lý `null`, hiểu giới hạn của hash và tránh lỗi khi dùng mảng mutable làm khóa.

## 2. `Arrays.hashCode`: tính hash theo một cấp

`Arrays.hashCode` có các overload cho các mảng primitive như `byte[]`, `short[]`, `int[]`, `long[]`, `char[]`, `float[]`, `double[]`, `boolean[]` và cho `Object[]`.

Ví dụ với mảng primitive:

```java
import java.util.Arrays;

public class PrimitiveArrayHashDemo {
    public static void main(String[] args) {
        int[] first = {10, 20, 30};
        int[] second = {10, 20, 30};
        int[] different = {10, 20, 31};

        System.out.println(Arrays.hashCode(first));
        System.out.println(Arrays.hashCode(second));
        System.out.println(Arrays.hashCode(different));
        System.out.println(Arrays.equals(first, second)); // true
    }
}
```

Hai mảng `first` và `second` có cùng nội dung nên `Arrays.hashCode` trả về cùng giá trị. Mảng `different` thường có hash khác, nhưng **không có bảo đảm rằng hai mảng khác nhau luôn có hash khác nhau**; va chạm hash là điều được phép.

### 2.1. Công thức tổng quát

Với các overload mảng, kết quả được xây dựng từ hash của các phần tử theo thứ tự. Có thể hình dung dạng tổng quát:

$$
h_0 = 1,\qquad h_{i+1} = 31h_i + e_i
$$

Trong đó `e_i` là giá trị hash tương ứng của phần tử tại vị trí `i`. Với phần tử tham chiếu, `null` đóng góp `0`, phần tử khác dùng `hashCode()`. Với primitive, API áp dụng cách chuyển đổi/hash phù hợp kiểu dữ liệu; ví dụ `long` được kết hợp hai nửa 32 bit, `float` và `double` dùng biểu diễn bit theo quy tắc của lớp wrapper.

Hệ số `31` là chi tiết của thuật toán API, không phải một giá trị mà ứng dụng cần tự tái triển khai. Khi cần hash mảng, hãy gọi overload có sẵn để bảo đảm cùng hợp đồng với `Arrays.equals`.

### 2.2. Mảng `Object[]` chỉ được xử lý nông

Với `Object[]`, mỗi phần tử được xử lý bằng `hashCode()` của chính đối tượng phần tử:

```java
import java.util.Arrays;

public class ObjectArrayHashDemo {
    public static void main(String[] args) {
        String[] first = {"Java", "Collections"};
        String[] second = {"Java", "Collections"};

        System.out.println(Arrays.hashCode(first)
                == Arrays.hashCode(second)); // true
        System.out.println(Arrays.equals(first, second)); // true
    }
}
```

Ở đây, `String` có `equals()` và `hashCode()` dựa trên nội dung, nên hai mảng có cùng chuỗi ở cùng vị trí cho hash bằng nhau.

Nhưng nếu phần tử là một mảng con:

```java
int[][] first = {
    {1, 2},
    {3, 4}
};

int[][] second = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.hashCode(first));
System.out.println(Arrays.hashCode(second));
```

`int[][]` là một mảng tham chiếu có phần tử kiểu `int[]`. Khi gọi `Arrays.hashCode(first)`, overload dành cho `Object[]` được sử dụng; mỗi `int[]` con được xử lý như một đối tượng thông thường. Mảng primitive không ghi đè `Object.hashCode()` theo nội dung, vì vậy hash nông không đi vào các số nguyên bên trong.

Do hash định danh có thể va chạm, không nên khẳng định hai kết quả trong ví dụ trên chắc chắn khác nhau. Điều chắc chắn là `Arrays.hashCode` **không đệ quy để tính hash nội dung của từng mảng con**.

## 3. `Arrays.deepHashCode`: tính hash đệ quy

`Arrays.deepHashCode(Object[])` dành cho mảng tham chiếu có thể chứa các phần tử lại là mảng. Phương thức đi sâu vào từng cấp:

- Nếu phần tử là `null`, phần tử đóng góp `0`.
- Nếu phần tử là mảng primitive, dùng hash theo nội dung của overload primitive tương ứng.
- Nếu phần tử là mảng tham chiếu, tiếp tục tính `deepHashCode` đệ quy.
- Nếu phần tử không phải mảng, dùng `hashCode()` của đối tượng đó.

Ví dụ:

```java
import java.util.Arrays;

public class DeepArrayHashDemo {
    public static void main(String[] args) {
        String[][] first = {
            {"Java", "5"},
            {"Collections"}
        };
        String[][] second = {
            {"Java", "5"},
            {"Collections"}
        };

        System.out.println(Arrays.deepHashCode(first)
                == Arrays.deepHashCode(second)); // true
        System.out.println(Arrays.deepEquals(first, second)); // true
    }
}
```

Hai mảng ngoài và các mảng con được tạo độc lập, nhưng có cùng nội dung. `deepHashCode` đi vào từng mảng con, vì vậy kết quả phù hợp với cấu trúc nội dung của hai cây mảng.

### 3.1. Mảng nhiều chiều primitive vẫn dùng được với `deepHashCode`

Một mảng hai chiều như `int[][]` thực chất là mảng tham chiếu có các phần tử `int[]`. Do đó, nó có thể truyền cho `deepHashCode(Object[])`:

```java
import java.util.Arrays;

int[][] matrixA = {{1, 2}, {3, 4}};
int[][] matrixB = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepHashCode(matrixA)
        == Arrays.deepHashCode(matrixB)); // true
```

Ngược lại, `int[]` không phải `Object[]`, nên không thể truyền trực tiếp cho `deepHashCode`:

```java
int[] values = {1, 2, 3};
System.out.println(Arrays.hashCode(values)); // Hợp lệ

// Arrays.deepHashCode(values); // LỖI BIÊN DỊCH: int[] không phải Object[]
```

Đối với mảng một chiều primitive, `Arrays.hashCode(int[])` chính là lựa chọn đúng. Không cần bọc từng số nguyên vào `Integer` chỉ để gọi `deepHashCode`.

### 3.2. Mảng primitive nằm bên trong `Object[]`

```java
import java.util.Arrays;

Object[] first = {
    "header",
    new int[] {10, 20},
    new String[] {"A", "B"}
};

Object[] second = {
    "header",
    new int[] {10, 20},
    new String[] {"A", "B"}
};

System.out.println(Arrays.deepHashCode(first)
        == Arrays.deepHashCode(second)); // true
```

Ở đây, `deepHashCode` nhận ra phần tử thứ hai là `int[]` và phần tử thứ ba là `String[]`, rồi tính hash theo nội dung của từng mảng con. Đây là điểm khác biệt chính so với `Arrays.hashCode(Object[])`.

## 4. So sánh `hashCode` với `equals`: phải chọn cùng độ sâu

Quy tắc hợp đồng Java yêu cầu: nếu hai đối tượng bằng nhau theo `equals()`, chúng phải có cùng `hashCode()`. Với mảng, `Arrays` cung cấp cặp phương thức tương ứng:

| Cấu trúc | So sánh nội dung | Tính hash |
| --- | --- | --- |
| Mảng primitive một chiều | `Arrays.equals(a, b)` | `Arrays.hashCode(a)` |
| Mảng tham chiếu một chiều, không cần so sánh mảng con theo nội dung | `Arrays.equals(a, b)` | `Arrays.hashCode(a)` |
| Mảng tham chiếu có cấu trúc mảng lồng nhau | `Arrays.deepEquals(a, b)` | `Arrays.deepHashCode(a)` |

Ví dụ đúng cho cấu trúc lồng:

```java
import java.util.Arrays;

Object[] left = {
    "order",
    new int[] {100, 200}
};
Object[] right = {
    "order",
    new int[] {100, 200}
};

boolean equal = Arrays.deepEquals(left, right);
int leftHash = Arrays.deepHashCode(left);
int rightHash = Arrays.deepHashCode(right);

System.out.println(equal);              // true
System.out.println(leftHash == rightHash); // true
```

Không dùng `Arrays.deepEquals` với `Arrays.hashCode` cho cùng một mô hình nội dung nếu phần tử mảng con được so sánh đệ quy: hai cấu trúc có thể bằng nhau theo deep equality nhưng hash nông không phản ánh cùng nội dung đệ quy.

### 4.1. Hash bằng nhau không chứng minh hai mảng bằng nhau

Hợp đồng chỉ yêu cầu:

$$
a \text{ bằng } b \implies \operatorname{hash}(a) = \operatorname{hash}(b)
$$

Chiều ngược lại **không đúng**:

$$
\operatorname{hash}(a) = \operatorname{hash}(b) \not\implies a \text{ bằng } b
$$

Hai mảng khác nội dung vẫn có thể va chạm hash. Vì vậy:

- Dùng `equals`/`deepEquals` để quyết định bằng nhau.
- Dùng hash để phân nhóm, chọn bucket hoặc hỗ trợ cấu trúc hash.
- Không dùng riêng giá trị hash làm ID duy nhất, checksum bảo mật hoặc bằng chứng nội dung không đổi.

## 5. Xử lý `null`

Hai phương thức có quy tắc rõ ràng nếu **tham số mảng ngoài cùng là `null`**:

```java
import java.util.Arrays;

int[] numbers = null;
Object[] objects = null;

System.out.println(Arrays.hashCode(numbers));     // 0
System.out.println(Arrays.deepHashCode(objects)); // 0
```

Với mảng tham chiếu có một phần tử `null`:

```java
import java.util.Arrays;

Object[] values = {"A", null, "C"};

System.out.println(Arrays.hashCode(values));
System.out.println(Arrays.deepHashCode(values));
```

Ở ví dụ này không có mảng lồng nhau, nên hai phương thức cho cùng kết quả: `null` đóng góp `0`; các chuỗi đóng góp hash nội dung của chúng.

Khi có phần tử là mảng con `null`, `deepHashCode` cũng xử lý phần tử đó như `null`, không cố truy cập mảng:

```java
Object[] nested = {
    new int[] {1, 2},
    null,
    new String[] {"x"}
};

System.out.println(Arrays.deepHashCode(nested)); // Hợp lệ
```

Không nhầm hai tình huống:

- Tham số `Object[]` bằng `null`: toàn bộ kết quả hash là `0`.
- Mảng có độ dài lớn hơn 0 nhưng chứa phần tử `null`: phần tử đó đóng góp `0`, các phần tử khác vẫn được xử lý.

## 6. Mảng có tham chiếu vòng: không dùng deep hash như thể có chu trình

`deepHashCode` được thiết kế để duyệt cấu trúc mảng lồng nhau. Nó **không phải thuật toán phát hiện chu trình**. Nếu một mảng trực tiếp hoặc gián tiếp chứa tham chiếu quay lại chính nó, kết quả của phép tính hash không được xác định theo hợp đồng API; cách triển khai đệ quy có thể dẫn tới đệ quy vô hạn và `StackOverflowError`.

Ví dụ không nên chạy:

```java
Object[] cyclic = new Object[1];
cyclic[0] = cyclic;

// Không gọi:
// Arrays.deepHashCode(cyclic);
// Cấu trúc tự tham chiếu không được deepHashCode hỗ trợ như một cây hữu hạn.
```

Với dữ liệu có khả năng chứa chu trình (object graph, cấu trúc liên kết hai chiều hoặc đồ thị), hãy tự định nghĩa chiến lược duyệt có tập `visited` theo định danh, hoặc dùng một mô hình dữ liệu khác có quy tắc hash rõ ràng. Không giả định `deepHashCode` sẽ tự xử lý tham chiếu vòng.

## 7. Dùng trong `equals()` và `hashCode()` của lớp tự định nghĩa

Một trường hợp thực tế là lớp có các trường mảng và cần định nghĩa equality theo nội dung. Nếu mảng lồng nhau, dùng đồng bộ hai phương thức deep:

```java
import java.util.Arrays;
import java.util.Objects;

public final class MatrixKey {
    private final String name;
    private final int[][] cells;

    public MatrixKey(String name, int[][] cells) {
        this.name = Objects.requireNonNull(name, "name");
        Objects.requireNonNull(cells, "cells");
        this.cells = new int[cells.length][];
        for (int i = 0; i < cells.length; i++) {
            this.cells[i] = cells[i] == null
                    ? null
                    : Arrays.copyOf(cells[i], cells[i].length);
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
        return name.equals(that.name)
                && Arrays.deepEquals(cells, that.cells);
    }

    @Override
    public int hashCode() {
        int result = name.hashCode();
        result = 31 * result + Arrays.deepHashCode(cells);
        return result;
    }
}
```

Lớp ví dụ:

- So sánh `cells` theo nội dung lồng nhau bằng `Arrays.deepEquals`.
- Tính hash của cùng trường bằng `Arrays.deepHashCode`.
- Sao chép phòng vệ mảng đầu vào để người gọi không thể sửa trực tiếp cấu trúc nội bộ qua tham chiếu ban đầu.
- Trường `name` là `String` bất biến; vì vậy ví dụ không cần sao chép nó.

Đây là ví dụ minh họa cho mảng hai chiều primitive. Trong thư viện thực tế, cần xác định rõ chính sách cho mảng con `null`, giá trị đầu vào, quyền truy cập và khả năng sửa đổi nội bộ.

### 7.1. Vì sao cần sao chép phòng vệ?

Giả sử một đối tượng được dùng làm khóa trong `HashMap`. Nếu nội dung mảng tham gia `equals`/`hashCode` thay đổi sau khi chèn, hash mới có thể khác hash lúc chèn. Khi đó, `get(key)` hoặc `remove(key)` có thể không tìm thấy entry theo bucket cũ.

Do vậy, một lớp dùng mảng trong equality/hash nên:

1. Giữ trạng thái tham gia hash bất biến trong suốt thời gian làm khóa; hoặc
2. Không dùng đối tượng mutable đó làm khóa trong hash-based collection; hoặc
3. Tạo snapshot/copy khi nhận dữ liệu và không để lộ tham chiếu có thể sửa.

Chỉ khai báo trường mảng là `final` **không làm nội dung mảng bất biến**. `final int[] values` chỉ ngăn gán lại tham chiếu `values`, vẫn có thể sửa `values[0]`.

## 8. Phân biệt với `Object.hashCode()` và `Arrays.asList(...)`

Mảng Java không ghi đè `equals()`/`hashCode()` để so sánh theo nội dung. Vì vậy:

```java
int[] a = {1, 2};
int[] b = {1, 2};

System.out.println(a.equals(b)); // false: so sánh định danh
System.out.println(a.hashCode() == b.hashCode()); // không được bảo đảm

System.out.println(java.util.Arrays.equals(a, b)); // true
System.out.println(java.util.Arrays.hashCode(a)
        == java.util.Arrays.hashCode(b)); // true
```

`Arrays.asList(array)` cũng không phải cách thay thế tổng quát cho `Arrays.hashCode`:

- Với `String[]`, `Arrays.asList(strings)` tạo list có các phần tử là chuỗi; `List.equals`/`hashCode` xét phần tử theo hợp đồng collection.
- Với mảng primitive như `int[]`, lời gọi `Arrays.asList(intArray)` suy ra một list có **một phần tử là chính mảng `int[]`**, không phải list các `Integer` tương ứng.
- `Arrays.asList` tạo list có kích thước cố định, được hỗ trợ bởi mảng gốc; nó không biến mảng nhiều chiều thành một cấu trúc deep equality tự động.

Nếu mục tiêu là hash mảng primitive, dùng overload `Arrays.hashCode` trực tiếp. Nếu mục tiêu là equality/hash cho mảng lồng nhau, dùng cặp `deepEquals`/`deepHashCode`.

## 9. Ví dụ tổng hợp: chọn đúng API theo cấu trúc

```java
import java.util.Arrays;

public class ArrayHashChoiceDemo {
    public static void main(String[] args) {
        int[] primitiveA = {1, 2};
        int[] primitiveB = {1, 2};

        System.out.println(Arrays.equals(primitiveA, primitiveB)); // true
        System.out.println(Arrays.hashCode(primitiveA)
                == Arrays.hashCode(primitiveB)); // true

        Object[] shallowA = {
            "row",
            new int[] {1, 2}
        };
        Object[] shallowB = {
            "row",
            new int[] {1, 2}
        };

        System.out.println(Arrays.equals(shallowA, shallowB)); // false
        // Phần tử int[] so sánh theo định danh ở mức shallow.

        System.out.println(Arrays.deepEquals(shallowA, shallowB)); // true
        System.out.println(Arrays.deepHashCode(shallowA)
                == Arrays.deepHashCode(shallowB)); // true

        int[][] matrixA = {{1, 2}, {3, 4}};
        int[][] matrixB = {{1, 2}, {3, 4}};

        System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
        System.out.println(Arrays.deepHashCode(matrixA)
                == Arrays.deepHashCode(matrixB)); // true
    }
}
```

Kết quả thể hiện ba tình huống:

1. Mảng primitive một chiều: dùng `equals` và `hashCode` cùng overload primitive.
2. Mảng tham chiếu chứa mảng con: so sánh/hash nông xử lý mảng con như đối tượng; dùng `deepEquals` và `deepHashCode` nếu cần so sánh cấu trúc.
3. Mảng hai chiều primitive: kiểu ngoài là `int[][]`, tức một `Object[]` chứa các `int[]`; có thể dùng API deep để đi vào từng hàng.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| `Arrays.hashCode(Object[])` tự đi sâu mọi mảng con | Đây là hash nông; phần tử mảng con được xử lý bằng `hashCode()` thông thường |
| `Arrays.deepHashCode(int[])` hợp lệ | Không; `int[]` không phải `Object[]`. Dùng `Arrays.hashCode(int[])` |
| `Arrays.hashCode(int[][])` tự tính hash sâu | `int[][]` khớp overload `Object[]`, nhưng hash chỉ xử lý một cấp. Dùng `deepHashCode` nếu cần nội dung từng `int[]` |
| Hai mảng khác nhau luôn có hash khác nhau | Hash có thể va chạm; hash bằng nhau không chứng minh nội dung bằng nhau |
| Hash sâu và equals nông có thể dùng lẫn | Chọn cặp cùng độ sâu: `equals/hashCode` hoặc `deepEquals/deepHashCode` |
| Mảng có tham chiếu vòng được deep hash tự xử lý | Chu trình không được hỗ trợ như cây hữu hạn; kết quả không xác định và có thể gây đệ quy quá sâu |
| Trường mảng `final` là bất biến | Nội dung phần tử vẫn có thể bị thay đổi |
| Dùng hash làm ID duy nhất | Hash chỉ hỗ trợ cấu trúc hash; không phải định danh không va chạm |

## 11. Quy tắc áp dụng

- Với mảng primitive một chiều, gọi overload `Arrays.hashCode` đúng kiểu.
- Với `Object[]` không có nhu cầu đi sâu mảng con, `Arrays.hashCode` là phép hash một cấp.
- Với mảng lồng nhau, dùng `Arrays.deepHashCode` và ghép với `Arrays.deepEquals` khi định nghĩa equality theo cấu trúc.
- Nếu mảng tham gia `equals`/`hashCode` của đối tượng, giữ dữ liệu bất biến hoặc sao chép phòng vệ; không để hash thay đổi khi đối tượng đang làm khóa.
- Không xem hash là giá trị duy nhất, checksum bảo mật hay dữ liệu định danh có thể lưu lâu dài.
- Không dùng `deepHashCode` cho cấu trúc có tham chiếu vòng; nếu cần xử lý đồ thị, hãy thiết kế thuật toán có phát hiện chu trình.

## Tài liệu tham khảo

- [Java SE 25 API – `Arrays.hashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#hashCode(java.lang.Object[])) — các overload tính hash nội dung một cấp cho mảng primitive và mảng tham chiếu.
- [Java SE 25 API – `Arrays.deepHashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html#deepHashCode(java.lang.Object[])) — quy tắc tính hash đệ quy cho mảng lồng nhau.
- [Java SE 25 API – `Arrays.equals` và `Arrays.deepEquals`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html) — các phép so sánh nội dung tương ứng.
- [Java SE 25 API – `Object.equals` và `Object.hashCode`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html) — hợp đồng equality/hash tổng quát.
