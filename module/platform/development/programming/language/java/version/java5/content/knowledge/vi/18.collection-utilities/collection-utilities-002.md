# Arrays.toString và Arrays.deepToString

## 1. Vì sao cần hai phương thức này?

Mảng trong Java là đối tượng, nhưng cách hiển thị trực tiếp một mảng thường không cho thấy các phần tử bên trong. Khi cần ghi log, debug hoặc kiểm tra dữ liệu trong lúc phát triển, hai phương thức `java.util.Arrays.toString(...)` và `Arrays.deepToString(...)` giúp tạo chuỗi biểu diễn dễ đọc.

Hai phương thức có từ **Java 5** và vẫn hữu ích trong Java hiện đại:

- `Arrays.toString(array)` biểu diễn **một mảng và các phần tử trực tiếp** của nó.
- `Arrays.deepToString(array)` biểu diễn **nội dung đệ quy của mảng đối tượng**, bao gồm các mảng con ở nhiều cấp.

Ví dụ:

```java
import java.util.Arrays;

int[] scores = {8, 9, 10};
System.out.println(Arrays.toString(scores));
// [8, 9, 10]

int[][] matrix = {
    {1, 2},
    {3, 4}
};
System.out.println(Arrays.deepToString(matrix));
// [[1, 2], [3, 4]]
```

Nếu chỉ in mảng bằng cách gọi `toString()` kế thừa từ `Object`, kết quả thường là tên lớp cùng mã băm của đối tượng, không phải danh sách phần tử. `Arrays.toString` và `Arrays.deepToString` được thiết kế để trình bày nội dung mảng theo cách dễ quan sát.

**Lưu ý:** Hai phương thức này tạo chuỗi phục vụ hiển thị; chúng không chuyển mảng thành định dạng lưu trữ có thể khôi phục như JSON, CSV hay một giao thức trao đổi dữ liệu.

## 2. `Arrays.toString`: biểu diễn các phần tử ở cấp hiện tại

`Arrays.toString` có các overload cho những mảng kiểu nguyên thủy và mảng tham chiếu:

| Kiểu mảng | Cách gọi |
| --- | --- |
| `boolean[]` | `Arrays.toString(booleanArray)` |
| `byte[]` | `Arrays.toString(byteArray)` |
| `char[]` | `Arrays.toString(charArray)` |
| `short[]` | `Arrays.toString(shortArray)` |
| `int[]` | `Arrays.toString(intArray)` |
| `long[]` | `Arrays.toString(longArray)` |
| `float[]` | `Arrays.toString(floatArray)` |
| `double[]` | `Arrays.toString(doubleArray)` |
| Mảng tham chiếu `Object[]` | `Arrays.toString(objectArray)` |

Ví dụ:

```java
import java.util.Arrays;

public class ArraysToStringDemo {
    public static void main(String[] args) {
        boolean[] enabled = {true, false, true};
        char[] letters = {'J', 'a', 'v', 'a'};
        double[] prices = {12.5, 18.0, 20.75};
        String[] names = {"An", "Bình", "Chi"};

        System.out.println(Arrays.toString(enabled));
        // [true, false, true]

        System.out.println(Arrays.toString(letters));
        // [J, a, v, a]

        System.out.println(Arrays.toString(prices));
        // [12.5, 18.0, 20.75]

        System.out.println(Arrays.toString(names));
        // [An, Bình, Chi]
    }
}
```

Các phần tử được ngăn cách bằng dấu phẩy và có khoảng trắng. Mảng rỗng được biểu diễn là `[]`.

Với mảng tham chiếu, mỗi phần tử được biểu diễn thông qua giá trị chuỗi của nó. Phần tử `null` được in thành chữ `null`; đối tượng thông thường dùng biểu diễn `toString()` của chính đối tượng đó.

```java
Object[] values = {"Java", 42, null, Boolean.TRUE};

System.out.println(Arrays.toString(values));
// [Java, 42, null, true]
```

Phương thức chỉ **đọc** mảng để tạo chuỗi; nó không sắp xếp, thay đổi phần tử hay sửa kích thước mảng.

## 3. `Arrays.deepToString`: biểu diễn đệ quy mảng lồng nhau

Mảng nhiều chiều trong Java thực chất là **mảng chứa các mảng**. Chẳng hạn, `int[][]` là một mảng mà mỗi phần tử có kiểu `int[]`. Nếu gọi `Arrays.toString` trên mảng ngoài, phương thức chỉ định dạng các phần tử trực tiếp; mỗi mảng con vẫn được biểu diễn như một đối tượng mảng riêng.

```java
import java.util.Arrays;

public class NestedArrayDemo {
    public static void main(String[] args) {
        int[][] matrix = {
            {1, 2},
            {3, 4}
        };

        System.out.println(Arrays.toString(matrix));
        // Các phần tử con có dạng như [I@...; không hiển thị các số bên trong.

        System.out.println(Arrays.deepToString(matrix));
        // [[1, 2], [3, 4]]
    }
}
```

`Arrays.deepToString(Object[])` đi sâu vào các phần tử nếu phần tử đó cũng là một mảng, rồi tiếp tục biểu diễn nội dung ở các cấp thấp hơn.

Ví dụ với mảng hỗn hợp:

```java
Object[] data = {
    "report",
    new int[] {10, 20},
    new String[] {"draft", "approved"},
    new Object[] {"owner", new long[] {100L, 200L}}
};

System.out.println(Arrays.deepToString(data));
// [report, [10, 20], [draft, approved], [owner, [100, 200]]]
```

Điểm cần nhớ:

- `deepToString` nhận một **mảng tham chiếu `Object[]`** ở cấp ngoài cùng.
- Các mảng kiểu nguyên thủy có thể xuất hiện **ở bên trong** mảng đối tượng và được định dạng nội dung đệ quy.
- Mảng rỗng ở một cấp được biểu diễn bằng `[]`.
- Phần tử không phải mảng vẫn dùng biểu diễn chuỗi thông thường của phần tử đó.

### 3.1. Không gọi `deepToString` trực tiếp cho một mảng nguyên thủy một chiều

`int[]` không phải `Object[]`; do đó đoạn sau không biên dịch:

```java
int[] numbers = {1, 2, 3};

// Không biên dịch: int[] không thể truyền vào deepToString(Object[])
// System.out.println(Arrays.deepToString(numbers));
```

Với mảng nguyên thủy một chiều, hãy dùng overload tương ứng của `Arrays.toString`:

```java
int[] numbers = {1, 2, 3};
System.out.println(Arrays.toString(numbers)); // [1, 2, 3]
```

Ngược lại, `int[][]` **có thể** truyền vào `deepToString`, vì kiểu mảng ngoài `int[][]` là một kiểu mảng tham chiếu có thể gán cho `Object[]`; từng phần tử của nó là `int[]`.

## 4. So sánh kết quả và lựa chọn đúng phương thức

| Dữ liệu | `Arrays.toString(...)` | `Arrays.deepToString(...)` |
| --- | --- | --- |
| `int[] {1, 2}` | `[1, 2]` | Không áp dụng trực tiếp |
| `String[] {"A", "B"}` | `[A, B]` | `[A, B]` |
| `int[][] {{1, 2}, {3, 4}}` | Biểu diễn từng `int[]` con bằng chuỗi đối tượng, thường có dạng `[I@...` | `[[1, 2], [3, 4]]` |
| `Object[] {"A", new int[] {1, 2}}` | `[A, [I@...]` | `[A, [1, 2]]` |
| Mảng rỗng | `[]` | `[]` |

Với một mảng một chiều chứa các chuỗi hoặc đối tượng không phải mảng, hai phương thức thường cho kết quả giống nhau. Sự khác biệt trở nên rõ khi có **mảng lồng nhau**.

Quy tắc thực hành:

- Mảng một chiều: dùng `Arrays.toString`.
- Mảng nhiều chiều hoặc mảng đối tượng chứa các mảng con: dùng `Arrays.deepToString`.
- Mảng đối tượng không lồng nhau: dùng `toString` là đủ; dùng `deepToString` cũng được nếu muốn định dạng nhất quán cho cấu trúc có thể lồng nhau.

Không nên dùng `deepToString` cho mọi trường hợp một cách máy móc: hãy chọn theo cấu trúc dữ liệu và mục tiêu đọc log.

## 5. Xử lý giá trị null, phần tử null và mảng rỗng

Ba trạng thái sau không giống nhau:

1. **Tham chiếu mảng là `null`**: không có đối tượng mảng.
2. **Mảng rỗng**: có đối tượng mảng nhưng không có phần tử.
3. **Mảng có phần tử `null`**: mảng tồn tại và có ít nhất một vị trí không chứa đối tượng.

Ví dụ:

```java
import java.util.Arrays;

String[] noArray = null;
String[] empty = {};
String[] withNull = {null};

System.out.println(Arrays.toString(noArray));  // null
System.out.println(Arrays.toString(empty));    // []
System.out.println(Arrays.toString(withNull)); // [null]

Object[] nestedNull = {null, new int[] {1, 2}};
System.out.println(Arrays.deepToString(nestedNull));
// [null, [1, 2]]
```

Cả hai phương thức đều biểu diễn tham chiếu mảng ngoài cùng bằng chữ `null` nếu overload phù hợp nhận được giá trị đó. `deepToString` cũng biểu diễn phần tử `null` bên trong thành chữ `null`.

### 5.1. Lời gọi `Arrays.toString(null)` có thể không biên dịch

`Arrays.toString` có nhiều overload cho các kiểu mảng khác nhau. Khi truyền literal `null` mà không có kiểu cụ thể, trình biên dịch không thể chọn duy nhất overload phù hợp:

```java
// Có thể báo lỗi ambiguous method call:
// Arrays.toString(null);
```

Hãy ép kiểu rõ ràng theo kiểu mảng mong muốn:

```java
System.out.println(Arrays.toString((int[]) null));    // null
System.out.println(Arrays.toString((Object[]) null)); // null
```

Với `deepToString`, tham số duy nhất có kiểu `Object[]`, nên có thể viết `Arrays.deepToString(null)`; trong mã dễ đọc, vẫn nên dùng biến có kiểu hoặc ép kiểu rõ nếu ngữ cảnh có thể gây nhầm lẫn.

## 6. Mảng tự tham chiếu: tránh đệ quy vô hạn

Mảng đối tượng có thể chứa chính nó hoặc chứa một mảng khác dẫn ngược về nó. Ví dụ:

```java
import java.util.Arrays;

public class CyclicArrayDemo {
    public static void main(String[] args) {
        Object[] values = new Object[2];
        values[0] = "root";
        values[1] = values;

        System.out.println(Arrays.deepToString(values));
        // [root, [...]]
    }
}
```

`Arrays.deepToString` nhận diện tham chiếu vòng giữa các mảng đang được duyệt và biểu diễn điểm quay lại bằng `[...]`, tránh đệ quy vô hạn.

Tham chiếu vòng gián tiếp cũng được xử lý:

```java
Object[] first = new Object[1];
Object[] second = new Object[1];

first[0] = second;
second[0] = first;

System.out.println(Arrays.deepToString(first));
// [[[...]]]
```

Đây là chi tiết hữu ích khi debug các cấu trúc mảng có tham chiếu lặp. Tuy nhiên, nó không có nghĩa mọi đồ thị đối tượng đều được duyệt sâu: phương thức chỉ đệ quy qua **các phần tử là mảng**. Nếu một phần tử là đối tượng thông thường và `toString()` của nó tự đệ quy, hành vi đó do lớp của đối tượng quyết định.

## 7. Phần tử tùy biến: kết quả còn phụ thuộc `toString()`

Với mảng `Object[]`, cả `toString` và `deepToString` đều phải tạo biểu diễn cho từng phần tử không phải mảng. Đối với đối tượng tự định nghĩa, kết quả phụ thuộc phương thức `toString()` của lớp đó.

```java
import java.util.Arrays;

final class User {
    private final String username;
    private final int level;

    User(String username, int level) {
        this.username = username;
        this.level = level;
    }

    @Override
    public String toString() {
        return "User{username='" + username + "', level=" + level + "}";
    }
}

public class ObjectArrayDemo {
    public static void main(String[] args) {
        User[] users = {
            new User("an", 3),
            new User("binh", 5)
        };

        System.out.println(Arrays.toString(users));
        // [User{username='an', level=3}, User{username='binh', level=5}]
    }
}
```

Nếu không override `toString()`, biểu diễn mặc định của `Object` thường có dạng tên lớp và mã băm, ví dụ `User@...`. Nó không tự in các trường của đối tượng.

`deepToString` cũng **không phản chiếu sâu qua các trường của object**. Ví dụ, nếu `User` có trường `int[] scores`, `deepToString(new Object[] {user})` vẫn gọi `user.toString()`; nó không tự mở trường `scores` để in các số.

Nếu cần log một cấu trúc object phức tạp, hãy định nghĩa `toString()` có chủ đích hoặc dùng serializer/logging framework phù hợp với yêu cầu. Tránh ghi thông tin nhạy cảm như mật khẩu, token hay dữ liệu cá nhân vào chuỗi log.

## 8. Ví dụ thực tế: log ma trận và dữ liệu lồng nhau

Ví dụ sau mô phỏng một kết quả tính toán có ma trận số nguyên và metadata hỗn hợp:

```java
import java.util.Arrays;

public class MatrixLogDemo {
    public static void main(String[] args) {
        int[][] latencyByRegion = {
            {12, 15, 11},
            {20, 18, 17},
            {9, 10, 8}
        };

        Object[] diagnostic = {
            "service=checkout",
            "status=healthy",
            latencyByRegion,
            new String[] {"database", "cache"}
        };

        System.out.println("Ma trận: "
                + Arrays.deepToString(latencyByRegion));

        System.out.println("Chẩn đoán: "
                + Arrays.deepToString(diagnostic));
    }
}
```

Kết quả:

```text
Ma trận: [[12, 15, 11], [20, 18, 17], [9, 10, 8]]
Chẩn đoán: [service=checkout, status=healthy, [[12, 15, 11], [20, 18, 17], [9, 10, 8]], [database, cache]]
```

Ở ví dụ này:

- `latencyByRegion` là `int[][]`, nên `deepToString` giúp nhìn toàn bộ các hàng.
- `diagnostic` là `Object[]`, chứa chuỗi, mảng hai chiều và mảng chuỗi.
- `deepToString` đi sâu qua các mảng con, giúp log cấu trúc dễ đọc mà không cần vòng lặp lồng nhau.

Trong hệ thống thật, cần cân nhắc kích thước mảng và dữ liệu được phép ghi log. Một mảng rất lớn có thể tạo chuỗi dài, tăng chi phí bộ nhớ và làm log khó tìm kiếm. Có thể giới hạn số phần tử hoặc chỉ ghi thống kê khi dữ liệu lớn.

## 9. Các lỗi thường gặp

| Sai lầm | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng `array.toString()` để in nội dung | Mảng kế thừa biểu diễn mặc định của `Object` | Dùng `Arrays.toString(array)` |
| Dùng `Arrays.toString(matrix)` rồi mong thấy số trong các hàng | Chỉ định dạng phần tử cấp ngoài; mảng con vẫn là object | Dùng `Arrays.deepToString(matrix)` |
| Gọi `deepToString(intArray)` với `int[]` | `int[]` không phải `Object[]` | Dùng `Arrays.toString(intArray)` |
| Cho rằng `deepToString` duyệt mọi trường của object | Phương thức chỉ đệ quy qua các phần tử mảng | Tự định nghĩa `toString()` hoặc dùng serializer phù hợp |
| Gọi `Arrays.toString(null)` trực tiếp | Nhiều overload khiến lời gọi nhập nhằng | Ép kiểu `(int[]) null`, `(Object[]) null` hoặc dùng biến có kiểu |
| Nhầm mảng `null` với mảng rỗng | Một bên không có đối tượng mảng, bên kia có độ dài 0 | Kiểm tra `array == null` và `array.length == 0` riêng |
| Dùng kết quả để đọc lại thành mảng | Đây là định dạng hiển thị, không phải serialization | Dùng JSON, định dạng nhị phân hoặc giao thức dữ liệu phù hợp |
| Ghi log mảng lớn không giới hạn | Chuỗi đầu ra lớn, tốn bộ nhớ và khó quan sát | Giới hạn số phần tử hoặc ghi tóm tắt |

## 10. Bài tập thực hành

**Bài tập 1 — Mảng nguyên thủy:** Tạo các mảng `int[]`, `double[]`, `char[]` và `boolean[]`. Dùng `Arrays.toString` để in từng mảng. Thử với mảng rỗng và giải thích kết quả.

**Bài tập 2 — Mảng nhiều chiều:** Tạo `int[][]` có ba hàng, mỗi hàng có độ dài khác nhau. So sánh `Arrays.toString(matrix)` và `Arrays.deepToString(matrix)`. Vì sao chỉ phương thức thứ hai hiển thị được nội dung từng hàng?

**Bài tập 3 — Mảng hỗn hợp:** Tạo `Object[]` gồm chuỗi, một `int[]`, một `String[]` và một phần tử `null`. In bằng cả hai phương thức, giải thích sự khác biệt.

**Bài tập 4 — Tham chiếu vòng:** Tạo một `Object[]` chứa chính nó. Dùng `Arrays.deepToString` và quan sát ký hiệu `[...]`. Thử tạo vòng tham chiếu gián tiếp qua hai mảng.

**Bài tập 5 — Đối tượng tùy biến:** Tạo lớp `Product` có mã và giá. Override `toString()`, sau đó đặt nhiều `Product` trong `Product[]` và in bằng `Arrays.toString`. Nêu lý do kết quả thay đổi khi bỏ override.

## 11. Ghi nhớ

- **`Arrays.toString`** in các phần tử trực tiếp của một mảng; có overload cho mảng nguyên thủy và mảng đối tượng.
- **`Arrays.deepToString`** đi sâu qua các phần tử là mảng, phù hợp với mảng nhiều chiều hoặc `Object[]` chứa các mảng con.
- `int[]` dùng `Arrays.toString`; `int[][]` có thể dùng `Arrays.deepToString` vì mảng ngoài là `Object[]`.
- Mảng `null`, mảng rỗng và mảng chứa phần tử `null` là ba trường hợp khác nhau; `Arrays.toString(null)` có thể nhập nhằng overload nếu không ép kiểu.
- Với phần tử là object thông thường, chuỗi phụ thuộc `toString()` của object; `deepToString` không tự phản chiếu qua các trường object.
- `deepToString` xử lý tham chiếu vòng giữa các mảng bằng ký hiệu `[...]`, nhưng kết quả của hai phương thức vẫn chỉ là **biểu diễn để đọc**, không phải định dạng serialization.

