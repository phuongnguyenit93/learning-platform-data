# Arrays.equals và Arrays.deepEquals

## 1. Vì sao cần phương thức so sánh mảng?

Trong Java, mảng là đối tượng, nhưng **mảng không ghi đè `equals(Object)` để so sánh nội dung**. Vì vậy, hai mảng khác nhau nhưng chứa cùng các phần tử vẫn có thể cho kết quả `false` khi dùng `==` hoặc gọi `equals` trực tiếp.

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // false
~~~

Hai biến trỏ đến hai đối tượng mảng riêng biệt. Phương thức `equals` kế thừa từ `Object` nên so sánh danh tính đối tượng, không duyệt từng phần tử.

Thư viện `java.util.Arrays` cung cấp hai phương thức quan trọng:

- **`Arrays.equals(...)`**: so sánh hai mảng một chiều theo nội dung các phần tử tương ứng.
- **`Arrays.deepEquals(...)`**: so sánh sâu hai mảng đối tượng, tiếp tục đi vào những phần tử bản thân chúng cũng là mảng.

Hai API này được giới thiệu từ Java 5 và vẫn hữu ích trong Java hiện đại, đặc biệt khi kiểm tra dữ liệu, viết test, so sánh kết quả xử lý, xây dựng lớp value object và xử lý mảng nhiều chiều.

Bài thuộc chương **Tiện ích collection** của module **JAVA_VERSION_JAVA5**. Trọng tâm là hiểu chính xác sự khác nhau giữa so sánh nông và so sánh sâu, chọn đúng overload theo kiểu mảng, xử lý `null` và giữ hợp đồng `equals`/`hashCode` khi mảng được dùng bên trong đối tượng.

## 2. `Arrays.equals`: so sánh nội dung của một mảng

Cách dùng cơ bản:

~~~java
import java.util.Arrays;

int[] expected = {10, 20, 30};
int[] actual = {10, 20, 30};

System.out.println(Arrays.equals(expected, actual)); // true
~~~

`Arrays.equals` trả về `true` khi:

1. Hai tham chiếu mảng giống nhau, hoặc cả hai cùng `null`.
2. Nếu chỉ một mảng là `null`, kết quả là `false`.
3. Nếu cả hai khác `null`, độ dài phải bằng nhau.
4. Mỗi cặp phần tử ở cùng vị trí phải bằng nhau theo quy tắc của kiểu phần tử.

Ví dụ:

~~~java
int[] a = {1, 2, 3};
int[] sameValues = {1, 2, 3};
int[] differentOrder = {3, 2, 1};
int[] differentLength = {1, 2};

System.out.println(Arrays.equals(a, sameValues));      // true
System.out.println(Arrays.equals(a, differentOrder));  // false
System.out.println(Arrays.equals(a, differentLength)); // false
~~~

**Thứ tự phần tử là một phần của giá trị mảng.** `Arrays.equals` không coi mảng là tập hợp không thứ tự. Nếu hai mảng chứa cùng các phần tử nhưng khác vị trí, chúng không bằng nhau theo phương thức này.

### Không làm thay đổi mảng

`Arrays.equals` chỉ đọc các phần tử để so sánh. Nó không sắp xếp, không sửa dữ liệu và không tạo ra một mảng kết quả. Nếu cần chuẩn hóa thứ tự trước khi so sánh, hãy thực hiện bước đó một cách có chủ đích trên bản sao nếu cần giữ nguyên dữ liệu gốc.

## 3. Các overload của Arrays.equals

`Arrays.equals` có overload cho tám loại mảng primitive và mảng đối tượng:

| Kiểu mảng | Cách gọi |
|---|---|
| `byte[]` | `Arrays.equals(byteA, byteB)` |
| `short[]` | `Arrays.equals(shortA, shortB)` |
| `int[]` | `Arrays.equals(intA, intB)` |
| `long[]` | `Arrays.equals(longA, longB)` |
| `char[]` | `Arrays.equals(charA, charB)` |
| `float[]` | `Arrays.equals(floatA, floatB)` |
| `double[]` | `Arrays.equals(doubleA, doubleB)` |
| `boolean[]` | `Arrays.equals(booleanA, booleanB)` |
| `Object[]` | `Arrays.equals(objectA, objectB)` |

Ví dụ với primitive:

~~~java
boolean[] flagsA = {true, false, true};
boolean[] flagsB = {true, false, true};

char[] codeA = {'J', 'A', 'V', 'A'};
char[] codeB = {'J', 'A', 'V', 'A'};

long[] idsA = {100L, 200L};
long[] idsB = {100L, 200L};

System.out.println(Arrays.equals(flagsA, flagsB)); // true
System.out.println(Arrays.equals(codeA, codeB));   // true
System.out.println(Arrays.equals(idsA, idsB));     // true
~~~

Không thể truyền trực tiếp `int[]` vào overload nhận `Object[]`. Mặc dù mọi mảng trong Java đều là đối tượng, mảng primitive không phải mảng đối tượng:

~~~java
int[] numbers = {1, 2, 3};

// Không biên dịch:
// Arrays.equals((Object[]) numbers, (Object[]) numbers);
~~~

Hãy chọn overload đúng với kiểu mảng. Với `int[]`, lời gọi `Arrays.equals(intArrayA, intArrayB)` tự chọn overload `int[]`.

## 4. So sánh mảng đối tượng bằng equals của từng phần tử

Với hai mảng `Object[]`, `Arrays.equals` so sánh các phần tử ở cùng vị trí bằng quy tắc `equals` của phần tử đó, có xử lý `null`.

~~~java
String[] namesA = {"An", "Bình"};
String[] namesB = {"An", "Bình"};

System.out.println(Arrays.equals(namesA, namesB)); // true
~~~

Các chuỗi là những đối tượng khác nhau hoặc có thể được tái sử dụng, nhưng `String.equals` so sánh nội dung chuỗi.

Phần tử `null` cũng được xử lý:

~~~java
String[] first = {"Java", null, "Collections"};
String[] second = {"Java", null, "Collections"};
String[] third = {"Java", "null", "Collections"};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(Arrays.equals(first, third));  // false
~~~

Hai phần tử cùng `null` được coi là bằng nhau. `null` không bằng chuỗi `"null"`.

### Mảng chứa các đối tượng nghiệp vụ

Nếu phần tử là một lớp tự định nghĩa, kết quả phụ thuộc vào hợp đồng `equals` của lớp đó:

~~~java
class UserId {
    private final long value;

    UserId(long value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof UserId)) {
            return false;
        }
        UserId other = (UserId) obj;
        return value == other.value;
    }

    @Override
    public int hashCode() {
        return (int) (value ^ (value >>> 32));
    }
}

UserId[] usersA = {new UserId(10L), new UserId(20L)};
UserId[] usersB = {new UserId(10L), new UserId(20L)};

System.out.println(Arrays.equals(usersA, usersB)); // true
~~~

`Arrays.equals` không tự biết ý nghĩa của `UserId`; nó gọi `equals` trên từng phần tử. Nếu lớp phần tử không ghi đè `equals`, phép so sánh có thể quay về so sánh danh tính đối tượng và cho kết quả khác mong đợi.

## 5. Vì sao Arrays.equals chưa đủ cho mảng nhiều chiều?

Trong Java, mảng nhiều chiều thực chất là **mảng chứa các mảng khác**. Ví dụ `int[][]` là mảng các tham chiếu `int[]`, không phải một vùng dữ liệu hai chiều có quy tắc `equals` đặc biệt.

~~~java
int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.equals(matrixA, matrixB)); // false
~~~

Ở cấp ngoài, `matrixA` và `matrixB` là `int[][]`, cũng là các mảng đối tượng vì phần tử của chúng là các tham chiếu `int[]`. Overload `Arrays.equals(Object[], Object[])` so sánh từng hàng bằng `equals` của mảng con. Mảng con không ghi đè `equals`, nên các hàng khác đối tượng không bằng nhau.

Nếu dùng lại đúng tham chiếu hàng, kết quả có thể khác:

~~~java
int[] row = {1, 2};

int[][] first = {row};
int[][] second = {row};

System.out.println(Arrays.equals(first, second)); // true
~~~

Hai mảng ngoài khác nhau nhưng phần tử hàng tại cùng vị trí là **cùng một đối tượng `row`**. Đây là so sánh tham chiếu của mảng con, không phải so sánh nội dung hàng.

**Kết luận:** `Arrays.equals` chỉ so sánh một cấp phần tử của mảng đang nhận. Nếu phần tử lại là mảng, nó không tự đi sâu vào các cấp tiếp theo.

## 6. Arrays.deepEquals: so sánh sâu mảng lồng nhau

`Arrays.deepEquals(Object[] a, Object[] b)` được thiết kế cho mảng đối tượng có thể chứa các mảng con. Nó so sánh đệ quy các phần tử; khi gặp một phần tử là mảng, nó tiếp tục dùng quy tắc so sánh phù hợp cho mảng đó.

~~~java
int[][] matrixA = {
    {1, 2},
    {3, 4}
};

int[][] matrixB = {
    {1, 2},
    {3, 4}
};

System.out.println(Arrays.deepEquals(matrixA, matrixB)); // true
~~~

Khác với `Arrays.equals`, phương thức này đi vào từng hàng và so sánh các phần tử primitive bên trong.

Ví dụ tổng quát hơn với mảng đối tượng lồng nhau:

~~~java
Object[] first = {
    "config",
    new int[] {10, 20},
    new Object[] {"READ", "WRITE"}
};

Object[] second = {
    "config",
    new int[] {10, 20},
    new Object[] {"READ", "WRITE"}
};

System.out.println(Arrays.equals(first, second));     // false
System.out.println(Arrays.deepEquals(first, second)); // true
~~~

`Arrays.equals` chỉ so sánh từng phần tử ở cấp ngoài. Hai phần tử `int[]` là hai mảng khác nhau nên không bằng nhau theo `equals` mặc định của mảng. `deepEquals` nhận ra phần tử đó là mảng primitive và so sánh nội dung; tương tự với `Object[]` lồng nhau.

### deepEquals chỉ nhận mảng đối tượng ở cấp ngoài

Chữ ký của phương thức là:

~~~java
Arrays.deepEquals(Object[] a1, Object[] a2)
~~~

Do đó, mảng primitive một chiều không thể truyền trực tiếp:

~~~java
int[] a = {1, 2};
int[] b = {1, 2};

// Không biên dịch:
// Arrays.deepEquals(a, b);
~~~

Với `int[]`, dùng `Arrays.equals(a, b)`.

Tuy nhiên, mảng primitive có thể nằm **bên trong mảng đối tượng**:

~~~java
Object[] a = {new int[] {1, 2}};
Object[] b = {new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

Và mảng hai chiều kiểu `int[][]` có thể truyền cho `deepEquals`, bởi vì ở cấp ngoài nó là `Object[]` gồm các phần tử `int[]`:

~~~java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

Đây là khác biệt quan trọng giữa **mảng primitive một chiều** và **mảng nhiều chiều có các hàng primitive**.

## 7. Quy tắc xử lý null

Cả `Arrays.equals` và `Arrays.deepEquals` đều xử lý tham chiếu mảng `null` theo cùng nguyên tắc:

| Mảng thứ nhất | Mảng thứ hai | Kết quả |
|---|---|---|
| `null` | `null` | `true` |
| `null` | Mảng rỗng | `false` |
| Mảng rỗng | Mảng rỗng cùng kiểu phù hợp | `true` |
| Mảng có phần tử | `null` | `false` |

Ví dụ:

~~~java
String[] absentA = null;
String[] absentB = null;
String[] empty = new String[0];
String[] values = {"Java"};

System.out.println(Arrays.equals(absentA, absentB)); // true
System.out.println(Arrays.equals(absentA, empty));   // false
System.out.println(Arrays.equals(empty, new String[0])); // true
System.out.println(Arrays.equals(values, null));     // false
~~~

Với mảng lồng nhau, phần tử `null` ở cùng vị trí cũng được so sánh an toàn:

~~~java
Object[] a = {"header", null, new int[] {1, 2}};
Object[] b = {"header", null, new int[] {1, 2}};

System.out.println(Arrays.deepEquals(a, b)); // true
~~~

Nếu một mảng con là `null` còn mảng con tương ứng là mảng rỗng, hai giá trị đó khác nhau:

~~~java
Object[] a = {null};
Object[] b = {new int[0]};

System.out.println(Arrays.deepEquals(a, b)); // false
~~~

### Lời gọi null có thể mơ hồ với Arrays.equals

`Arrays.equals` có nhiều overload cho các kiểu mảng. Vì literal `null` có thể chuyển đổi sang nhiều kiểu mảng, lời gọi sau có thể không biên dịch do mơ hồ:

~~~java
// Có thể gây lỗi chọn overload:
// Arrays.equals(null, null);
~~~

Hãy ép kiểu để nêu rõ kiểu mảng muốn so sánh:

~~~java
System.out.println(
    Arrays.equals((int[]) null, (int[]) null)
); // true

System.out.println(
    Arrays.equals((String[]) null, (String[]) null)
); // true
~~~

`Arrays.deepEquals` chỉ có overload nhận `Object[]`, nên hai đối số `null` không tạo cùng loại mơ hồ overload:

~~~java
System.out.println(Arrays.deepEquals(null, null)); // true
~~~

Trong mã ứng dụng, nên dùng biến có kiểu rõ ràng hoặc ép kiểu tại vị trí gọi để ý định được minh bạch.

## 8. So sánh float và double có quy tắc đặc biệt

Với mảng `float[]` và `double[]`, `Arrays.equals` không chỉ dùng phép `==` primitive thông thường. Quy tắc được xác định tương ứng với `Float.equals` và `Double.equals`:

- Hai giá trị NaN được coi là bằng nhau.
- `+0.0` và `-0.0` được coi là khác nhau.

Ví dụ:

~~~java
double[] positiveZero = {+0.0d};
double[] negativeZero = {-0.0d};

double[] nanA = {Double.NaN};
double[] nanB = {Double.NaN};

System.out.println(positiveZero[0] == negativeZero[0]); // true
System.out.println(Arrays.equals(positiveZero, negativeZero)); // false
System.out.println(Arrays.equals(nanA, nanB)); // true
~~~

Sự khác biệt này quan trọng khi kiểm thử thuật toán số học, dữ liệu khoa học hoặc dữ liệu có thể chứa NaN và số 0 có dấu.

Với mảng `Double[]`, `Arrays.equals(Object[], Object[])` gọi `equals` trên các phần tử `Double`, cũng có quy tắc tương ứng. Với mảng lồng `double[]` bên trong `Object[]`, `deepEquals` đi xuống và áp dụng overload chuyên biệt cho `double[]`.

Không nên tự thay thế `Arrays.equals(double[], double[])` bằng vòng lặp dùng `a[i] == b[i]` nếu mong muốn giữ đúng hợp đồng so sánh của API.

## 9. Phân biệt equals, deepEquals và so sánh tham chiếu

| Phương thức/biểu thức | So sánh gì? | Mảng lồng nhau |
|---|---|---|
| `a == b` | Hai biến có trỏ cùng đối tượng mảng? | Không đi vào phần tử |
| `a.equals(b)` | Mặc định vẫn là danh tính đối tượng | Không đi vào phần tử |
| `Arrays.equals(a, b)` | Nội dung một cấp phần tử | Mảng con được so bằng `equals` của chính phần tử |
| `Arrays.deepEquals(a, b)` | Nội dung đệ quy của mảng đối tượng | Có đi vào các mảng con |

Một ví dụ tổng hợp:

~~~java
String[] a = {"A", "B"};
String[] b = {"A", "B"};

System.out.println(a == b);                  // false
System.out.println(a.equals(b));             // false
System.out.println(Arrays.equals(a, b));     // true
System.out.println(Arrays.deepEquals(a, b)); // true
~~~

Với mảng một chiều chứa `String`, `equals` và `deepEquals` cho cùng kết quả. `deepEquals` phát huy tác dụng khi phần tử của mảng lại là mảng.

**Không dùng `deepEquals` như một cách tổng quát để so sánh mọi đối tượng tùy ý.** Nó chuyên xử lý cấu trúc mảng lồng nhau. Với các đối tượng không phải mảng, phương thức vẫn dựa vào `equals` của đối tượng đó.

## 10. Hợp đồng hashCode đi kèm với equals

Khi một lớp dùng mảng làm trạng thái và định nghĩa `equals` dựa trên nội dung mảng, nó phải định nghĩa `hashCode` nhất quán.

Các API đi kèm là:

- `Arrays.hashCode(...)`: mã băm nội dung mảng một chiều.
- `Arrays.deepHashCode(Object[])`: mã băm đệ quy cho mảng đối tượng có thể lồng nhau.

Quy tắc bắt buộc:

**Nếu hai mảng bằng nhau theo `Arrays.equals`, mã băm tương ứng theo `Arrays.hashCode` phải bằng nhau.** Với so sánh sâu, dùng cặp `deepEquals` và `deepHashCode` tương ứng.

~~~java
int[] first = {1, 2, 3};
int[] second = {1, 2, 3};

System.out.println(Arrays.equals(first, second)); // true
System.out.println(
    Arrays.hashCode(first) == Arrays.hashCode(second)
); // true
~~~

Ví dụ mảng lồng nhau:

~~~java
Object[] a = {new int[] {1, 2}, new String[] {"X", "Y"}};
Object[] b = {new int[] {1, 2}, new String[] {"X", "Y"}};

System.out.println(Arrays.deepEquals(a, b)); // true
System.out.println(
    Arrays.deepHashCode(a) == Arrays.deepHashCode(b)
); // true
~~~

Không dùng `a.hashCode()` hoặc `array.hashCode()` để thay cho `Arrays.hashCode` hay `Arrays.deepHashCode`. `Object.hashCode()` của mảng không băm nội dung các phần tử.

### Ví dụ value object chứa mảng primitive

~~~java
import java.util.Arrays;

final class ByteKey {
    private final byte[] bytes;

    ByteKey(byte[] bytes) {
        if (bytes == null) {
            throw new IllegalArgumentException("bytes không được null");
        }
        this.bytes = bytes.clone();
    }

    public byte[] getBytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof ByteKey)) {
            return false;
        }
        ByteKey other = (ByteKey) obj;
        return Arrays.equals(bytes, other.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Lớp `ByteKey` sao chép mảng khi nhận dữ liệu và khi trả ra ngoài để caller không thể thay đổi trạng thái nội bộ. `equals` so sánh nội dung byte, còn `hashCode` dùng cùng định nghĩa giá trị.

Nếu lớp cần lưu cấu trúc mảng lồng nhau, hãy thiết kế sao chép phòng vệ phù hợp với độ sâu và tính biến đổi của phần tử; `clone()` của mảng chỉ tạo bản sao nông.

## 11. Mảng lồng nhau và cấu trúc dữ liệu không đều

Java cho phép mảng nhiều chiều có các hàng dài khác nhau:

~~~java
int[][] left = {
    {1, 2},
    {3},
    {}
};

int[][] right = {
    {1, 2},
    {3},
    {}
};

System.out.println(Arrays.deepEquals(left, right)); // true
~~~

`deepEquals` so sánh từng mảng con tương ứng. Các hàng không cần có cùng độ dài với nhau; chỉ cần từng cặp hàng tương ứng có nội dung bằng nhau.

Nếu một hàng khác nội dung hoặc khác độ dài, kết quả là `false`:

~~~java
int[][] a = {{1, 2}, {3}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.deepEquals(a, b)); // false
~~~

Mảng ngoài và từng mảng con đều được so sánh theo vị trí. Nếu đổi thứ tự các hàng, kết quả cũng thay đổi.

### Mảng có cấu trúc trộn kiểu

Một `Object[]` có thể chứa nhiều loại phần tử, kể cả các mảng primitive và mảng đối tượng:

~~~java
Object[] recordA = {
    "order-01",
    new int[] {2, 4},
    new String[] {"PAID", "SHIPPED"}
};

Object[] recordB = {
    "order-01",
    new int[] {2, 4},
    new String[] {"PAID", "SHIPPED"}
};

System.out.println(Arrays.deepEquals(recordA, recordB)); // true
~~~

`deepEquals` nhận biết các loại mảng ở phần tử và áp dụng phép so sánh chuyên biệt. Các phần tử không phải mảng được so sánh bằng `equals`.

Dù vậy, với dữ liệu nghiệp vụ phức tạp, một lớp có trường rõ ràng thường dễ bảo trì hơn một `Object[]` trộn nhiều kiểu. `deepEquals` là công cụ so sánh, không thay thế thiết kế mô hình dữ liệu.

## 12. Khi nào dùng equals, khi nào dùng deepEquals?

Có thể quyết định theo cấu trúc của mảng:

| Dữ liệu | Phương thức nên dùng | Ví dụ |
|---|---|---|
| Mảng primitive một chiều | `Arrays.equals` | `int[]`, `byte[]`, `double[]` |
| Mảng đối tượng một chiều, phần tử có `equals` phù hợp | `Arrays.equals` | `String[]`, `Integer[]`, `UserId[]` |
| Mảng chứa các mảng con | `Arrays.deepEquals` | `int[][]`, `String[][]`, `Object[][]` |
| Mảng `Object[]` có phần tử primitive array hoặc object array | `Arrays.deepEquals` | `new Object[] {new int[] {1}}` |
| Hai tham chiếu mảng cần kiểm tra cùng đối tượng | `==` | Kiểm tra identity hoặc `null` |
| Hai collection như `List` hoặc `Set` | Dùng `equals` của collection | `listA.equals(listB)` |

Một số ví dụ nhanh:

~~~java
int[] idsA = {1, 2};
int[] idsB = {1, 2};
System.out.println(Arrays.equals(idsA, idsB)); // true

String[][] namesA = {{"An"}, {"Bình"}};
String[][] namesB = {{"An"}, {"Bình"}};
System.out.println(Arrays.deepEquals(namesA, namesB)); // true
~~~

Nếu mảng chỉ có một cấp và phần tử không phải mảng, `Arrays.equals` thường là lựa chọn trực tiếp. Nếu có cấu trúc mảng lồng nhau, dùng `deepEquals` để so sánh đến các cấp con.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Dùng `array1.equals(array2)` để so nội dung | Mảng không override `Object.equals` | Dùng `Arrays.equals` hoặc `deepEquals` |
| Dùng `Arrays.equals` cho mảng hai chiều và mong nội dung sâu | Nó chỉ so một cấp; hàng con vẫn so bằng `equals` | Dùng `Arrays.deepEquals` |
| Gọi `Arrays.deepEquals(intArrayA, intArrayB)` | `int[]` không phải `Object[]` | Dùng `Arrays.equals(intArrayA, intArrayB)` |
| So sánh mảng mà bỏ qua thứ tự | API so theo vị trí | Chuẩn hóa trên bản sao hoặc dùng collection phù hợp nếu nghiệp vụ không thứ tự |
| Gọi `Arrays.equals(null, null)` | Mơ hồ giữa nhiều overload | Ép kiểu null theo kiểu mảng mong muốn |
| Dùng `array.hashCode()` cho hash nội dung | Đây là hash theo danh tính mảng | Dùng `Arrays.hashCode` hoặc `deepHashCode` |
| So hash code để kết luận hai mảng bằng nhau | Hash có thể va chạm | Dùng `equals` tương ứng |
| Sao chép nông nhưng nghĩ đã tách mọi phần tử | Mảng con hoặc đối tượng vẫn được chia sẻ | Xác định độ sâu sao chép cần thiết |
| Dùng `deepEquals` cho object graph tùy ý | Nó chỉ xử lý đệ quy cấu trúc mảng | Thiết kế `equals` theo mô hình đối tượng |

### Lưu ý về cấu trúc vòng lặp

`deepEquals` được thiết kế cho cấu trúc mảng lồng nhau thông thường. Tránh tạo các mảng `Object[]` tự tham chiếu hoặc tạo chu trình gián tiếp giữa các mảng khi gọi so sánh sâu. Đây không phải mô hình dữ liệu phù hợp cho phép so sánh đệ quy dạng cây thông thường và có thể dẫn đến đệ quy không kết thúc.

## 14. Ví dụ thực hành: kiểm tra kết quả xử lý dữ liệu

Giả sử một hàm tạo ma trận phân quyền theo hàng và cột. Ta muốn kiểm tra kết quả thực tế với kết quả mong đợi:

~~~java
import java.util.Arrays;

public class MatrixCheckDemo {

    static int[][] buildPermissions() {
        return new int[][] {
            {1, 0, 1},
            {1, 1, 0}
        };
    }

    public static void main(String[] args) {
        int[][] expected = {
            {1, 0, 1},
            {1, 1, 0}
        };

        int[][] actual = buildPermissions();

        if (!Arrays.deepEquals(expected, actual)) {
            throw new AssertionError("Ma trận quyền không đúng");
        }

        System.out.println("Kết quả đúng");
    }
}
~~~

Nếu thay `deepEquals` bằng `equals`, kiểm tra sẽ thất bại vì các hàng là những mảng con riêng. Dùng `deepEquals` phản ánh đúng yêu cầu: **mọi giá trị ở từng hàng và từng cột phải giống nhau**.

Với dữ liệu test có nhiều chiều, đây là cách đơn giản để so sánh cấu trúc mà không cần viết vòng lặp lồng nhau thủ công.

### Viết kiểm tra cho mảng một chiều

~~~java
int[] expectedIds = {10, 20, 30};
int[] actualIds = loadIds();

if (!Arrays.equals(expectedIds, actualIds)) {
    throw new AssertionError("Danh sách ID không khớp");
}
~~~

Ở đây `int[]` là mảng một chiều nên `Arrays.equals` là đúng. Không cần dùng `deepEquals`.

## 15. Bài tập tự kiểm tra

### Bài 1 — So sánh mảng primitive

~~~java
int[] a = {1, 2, 3};
int[] b = {1, 2, 3};
int[] c = {3, 2, 1};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.equals(a, c));
~~~

**Đáp án:** `true`, `false`. Hai mảng đầu có cùng độ dài và giá trị theo từng vị trí; mảng `c` đảo thứ tự.

### Bài 2 — So sánh mảng hai chiều

~~~java
int[][] a = {{1, 2}, {3, 4}};
int[][] b = {{1, 2}, {3, 4}};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
~~~

**Đáp án:** `false`, `true`. `equals` so sánh từng hàng bằng identity của mảng con; `deepEquals` đi sâu vào các phần tử primitive.

### Bài 3 — Mảng đối tượng có chứa mảng primitive

~~~java
Object[] a = {new int[] {7, 8}};
Object[] b = {new int[] {7, 8}};

System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.deepEquals(a, b));
~~~

**Đáp án:** `false`, `true`. `equals` thấy hai mảng `int[]` khác tham chiếu; `deepEquals` nhận biết và so sánh nội dung mảng primitive.

### Bài 4 — Null và mảng rỗng

~~~java
String[] a = null;
String[] b = new String[0];

System.out.println(Arrays.equals(a, null));
System.out.println(Arrays.equals(a, b));
System.out.println(Arrays.equals(b, new String[0]));
~~~

**Đáp án:** `true`, `false`, `true`. Hai tham chiếu null bằng nhau; null khác mảng rỗng; hai mảng rỗng cùng kiểu có nội dung bằng nhau.

### Bài 5 — Thứ tự mảng con

~~~java
String[][] a = {{"READ", "WRITE"}};
String[][] b = {{"WRITE", "READ"}};

System.out.println(Arrays.deepEquals(a, b));
~~~

**Đáp án:** `false`. `deepEquals` giữ nguyên thứ tự phần tử trong từng mảng con.

### Bài 6 — Chọn phương thức đúng

Bạn có hai biến `byte[] digestA` và `byte[] digestB`, muốn kiểm tra nội dung byte giống nhau. Chọn `equals`, `Arrays.equals` hay `Arrays.deepEquals`?

**Đáp án:** `Arrays.equals(digestA, digestB)`. Đây là mảng primitive một chiều; `deepEquals` không nhận trực tiếp `byte[]`, còn `equals` của mảng so sánh identity.

### Bài 7 — Hợp đồng hash code

Nếu `Arrays.equals(a, b)` trả về `true`, dùng phương thức nào để lấy hash code nội dung tương ứng? Nếu `a` và `b` là `Object[]` lồng nhiều mảng con thì sao?

**Đáp án:** mảng một chiều dùng `Arrays.hashCode`; cấu trúc mảng lồng nhau dùng `Arrays.deepHashCode`. Hai mảng bằng nhau theo phương thức equals tương ứng phải có hash code bằng nhau.

## 16. Ghi nhớ khi áp dụng trong Java hiện đại

**`Arrays.equals` so sánh nội dung một cấp; `Arrays.deepEquals` so sánh đệ quy các mảng con.** Với mảng primitive một chiều, chọn overload `equals` đúng kiểu. Với `Object[]` chứa mảng lồng nhau hoặc mảng nhiều chiều như `int[][]`, dùng `deepEquals`. Với phần tử không phải mảng, cả hai phương thức dựa trên hợp đồng `equals` của phần tử đó.

Luôn nhớ rằng mảng là đối tượng nhưng không có `equals` nội dung mặc định; thứ tự phần tử có ý nghĩa; `null` khác mảng rỗng; và `float`/`double` có quy tắc so sánh đặc biệt theo wrapper tương ứng. Nếu lớp tự định nghĩa `equals` dựa trên mảng, hãy dùng `Arrays.hashCode` hoặc `Arrays.deepHashCode` tương ứng để giữ hợp đồng `hashCode`. Các API này vẫn là lựa chọn chuẩn, đơn giản và rõ ràng cho việc so sánh mảng trong Java hiện đại.
