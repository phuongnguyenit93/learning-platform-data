# So sánh giá trị bằng `equals` và so sánh tham chiếu bằng `==`

Trong Java, hai biểu thức *có cùng giá trị* chưa chắc đang *trỏ đến cùng một đối tượng*. Sự khác biệt này đặc biệt quan trọng khi dùng các lớp bao kiểu nguyên thủy (wrapper) như `Integer`, `Long`, `Double`, `Boolean`. Từ Java 5, cơ chế **autoboxing** tự chuyển giá trị nguyên thủy thành wrapper, còn **unboxing** chuyển wrapper thành giá trị nguyên thủy. Nhờ đó, cùng một dấu `==` có thể mang ý nghĩa khác nhau tùy kiểu của toán hạng.

Bài học thuộc chương **Boxing và unboxing** của nền tảng Java 5, tập trung vào những quy tắc vẫn được áp dụng trong Java hiện đại: chọn `equals` khi so sánh giá trị đối tượng, chọn `==` khi so sánh giá trị nguyên thủy hoặc cố ý kiểm tra danh tính tham chiếu, và luôn kiểm tra nguy cơ `null` trước khi unboxing.

## 1. Phân biệt giá trị và danh tính đối tượng

- **Bằng nhau về giá trị (value equality):** hai đối tượng biểu diễn cùng một thông tin theo định nghĩa của phương thức `equals(Object)`.
- **Cùng tham chiếu (reference identity):** hai biến tham chiếu trỏ đến chính xác **một** đối tượng. Toán tử `==` giữa các tham chiếu kiểm tra điều này.
- **Bằng nhau ở kiểu nguyên thủy:** toán tử `==` so sánh trực tiếp hai giá trị nguyên thủy, sau các phép chuyển kiểu số cần thiết nếu có.

Ví dụ:

~~~java
int first = 1000;
int second = 1000;
System.out.println(first == second); // true: so sánh hai giá trị int

Integer a = 1000; // autoboxing
Integer b = 1000; // autoboxing

System.out.println(a.equals(b)); // true: cùng kiểu Integer, cùng giá trị 1000
// a == b chỉ hỏi có cùng đối tượng hay không.
// Không dùng kết quả của a == b để kết luận hai số có bằng nhau.
~~~

Với `Integer`, phương thức `equals` so sánh giá trị `int` được bao bên trong, đồng thời yêu cầu đối tượng bên kia cũng là `Integer`. Ngược lại, `a == b` ở ví dụ trên là phép so sánh tham chiếu, nên kết quả không được dùng làm tiêu chí bằng nhau về số học.

| Biểu thức | Kiểu tham gia | Ý nghĩa |
|---|---|---|
| `intA == intB` | `int` và `int` | So sánh giá trị số nguyên |
| `wrapperA == wrapperB` | Hai tham chiếu `Integer` | Kiểm tra có cùng đối tượng |
| `wrapperA.equals(wrapperB)` | Hai `Integer` | So sánh giá trị theo `Integer.equals` |
| `wrapperA == intB` | `Integer` và `int` | Unbox `Integer` rồi so sánh giá trị |
| `Objects.equals(a, b)` | Hai tham chiếu đối tượng | So sánh có xử lý `null`; nếu cần sẽ dùng `a.equals(b)` |

**Quy tắc cốt lõi:** `==` không tự động có nghĩa là “so sánh số” chỉ vì hai biến đang chứa đối tượng bao số.

## 2. Khi nào `==` thực hiện unboxing?

Nếu một toán hạng là kiểu số nguyên thủy và toán hạng còn lại là wrapper tương ứng hoặc tương thích, Java có thể unbox wrapper rồi thực hiện phép so sánh số. Các kiểu số sau đó có thể được mở rộng (*binary numeric promotion*) theo quy tắc ngôn ngữ.

~~~java
Integer boxed = 1000;
int plain = 1000;
long wider = 1000L;

System.out.println(boxed == plain); // true: boxed được unbox thành int
System.out.println(boxed == wider); // true: unbox rồi so sánh số với long

Integer left = 1000;
Integer right = 1000;
// left == right: so sánh tham chiếu vì cả hai đều là Integer
System.out.println(left.equals(right)); // true: so sánh giá trị
~~~

Điểm mấu chốt là **kiểu khai báo của biểu thức**, không phải cách số xuất hiện trên màn hình. Đừng cố “ép” `==` thành so sánh giá trị bằng cách lẫn lộn wrapper với primitive; unboxing có thể phát sinh `NullPointerException` nếu wrapper là `null`.

Một cặp wrapper **khác lớp**, như `Integer` và `Long`, cũng không tự động unbox chỉ vì cả hai đều biểu diễn số. Ví dụ `integerWrapper == longWrapper` không biên dịch được khi hai biến có kiểu `Integer` và `Long`. Nếu thực sự muốn so sánh chúng về số, hãy chọn chính sách chuyển kiểu rõ ràng:

~~~java
Integer count = 10;
Long limit = 10L;

System.out.println(count.equals(limit)); // false: Integer khác Long
System.out.println(count.longValue() == limit.longValue()); // true
~~~

Cách chuyển về `long` trong ví dụ phù hợp với hai kiểu nguyên này. Với các kiểu số khác, đặc biệt là `float`, `double` hoặc số rất lớn, hãy xét trước khả năng mất độ chính xác hoặc tràn kiểu; không có một phép ép kiểu chung nào luôn đúng.

## 3. Wrapper cache: vì sao `==` đôi khi lại trả về `true`?

Autoboxing thường dùng cơ chế tái sử dụng một số đối tượng wrapper. Java bảo đảm kết quả boxing của những giá trị hằng nhất định có cùng tham chiếu, trong đó có giá trị `int` từ `-128` đến `127`, các giá trị `boolean`, `byte` và một số giá trị `char`. Một số JVM có thể mở rộng khoảng cache cho `Integer`.

~~~java
Integer smallA = 42;
Integer smallB = 42;

System.out.println(smallA == smallB);      // true: giá trị boxing được bảo đảm dùng chung
System.out.println(smallA.equals(smallB)); // true

Integer largeA = 1000;
Integer largeB = 1000;

System.out.println(largeA.equals(largeB)); // true
// largeA == largeB có thể true hoặc false tùy cách JVM tái sử dụng đối tượng
~~~

Hai điều cần nhớ:

1. Cache là một **chi tiết tối ưu hóa và một số bảo đảm giới hạn về boxing**, không phải hợp đồng so sánh giá trị của wrapper.
2. Kết quả `==` trông có vẻ đúng với một tập dữ liệu nhỏ có thể sai khi giá trị lớn hơn, cấu hình JVM thay đổi hoặc cách tạo đối tượng khác đi.

Vì thế, **không viết** điều kiện nghiệp vụ như `if (userIdA == userIdB)` khi `userIdA` và `userIdB` đều là `Integer`. Hãy dùng `equals` hoặc `Objects.equals` tùy việc chúng có thể là `null` hay không.

## 4. `null`: khác biệt quan trọng giữa `equals`, `==` và unboxing

`null` là trạng thái “không tham chiếu đến đối tượng nào”. Khi cả hai toán hạng là tham chiếu, `==` có thể kiểm tra `null` an toàn. Tuy nhiên, unboxing `null` sẽ ném `NullPointerException`.

~~~java
Integer quantity = null;

System.out.println(quantity == null); // true, không unbox
System.out.println(quantity != null && quantity == 0); // false, đoản mạch an toàn

// System.out.println(quantity == 0);   // NullPointerException khi unbox
// System.out.println(quantity.equals(0)); // NullPointerException vì gọi phương thức trên null
~~~

Nếu ứng dụng sử dụng Java 7 trở lên, `java.util.Objects.equals(a, b)` là lựa chọn gọn khi một trong hai đối tượng có thể `null`:

~~~java
import java.util.Objects;

Integer requested = null;
Integer actual = 0;

System.out.println(Objects.equals(requested, actual)); // false
System.out.println(Objects.equals(requested, null));   // true
System.out.println(Objects.equals(10, 10));             // true
~~~

`Objects.equals` xử lý cả trường hợp hai tham chiếu đều `null`; khi cả hai khác `null`, nó dựa vào `equals` của đối tượng. Nó **không** biến `Integer(10)` và `Long(10)` thành hai giá trị số bằng nhau.

> **Lưu ý phiên bản:** autoboxing/unboxing có từ Java 5, còn `Objects.equals` được bổ sung từ Java 7. Nếu cần biên dịch cho Java 5, có thể viết `a == b || (a != null && a.equals(b))` để kiểm tra hai tham chiếu một cách an toàn.

Tương tự, `Boolean enabled = null; if (enabled) { ... }` gây lỗi do unboxing `null`. Cần định nghĩa rõ `null` mang ý nghĩa gì trong mô hình dữ liệu; không tự coi nó bằng `false`.

## 5. `equals` có kiểm tra cùng kiểu wrapper

Các wrapper số có định nghĩa `equals` riêng. `Integer.equals` chỉ coi đối tượng bên kia bằng nó nếu đối tượng đó là `Integer` và có cùng giá trị `int`. `Long.equals` tuân theo nguyên tắc tương tự với `Long`.

~~~java
Integer intValue = 7;
Long longValue = 7L;

System.out.println(intValue.equals(7));         // true: 7 được boxing thành Integer
System.out.println(intValue.equals(longValue)); // false: khác lớp wrapper
System.out.println(intValue.longValue() == longValue.longValue()); // true
~~~

Sự khác nhau này có ý nghĩa thực tế khi xử lý đầu vào kiểu `Number`, khóa trong `Map` hay dữ liệu được chuyển từ JSON. Phải thống nhất kiểu dữ liệu (`Integer`, `Long`, v.v.) tại ranh giới hệ thống. Không nên dựa vào chuyển kiểu ngầm để che sự khác nhau về schema.

**Ngoại lệ đáng chú ý đối với số thực:** `Float.equals` và `Double.equals` không hoàn toàn giống phép `==` trên các primitive tương ứng, do quy tắc biểu diễn số thực IEEE 754.

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false theo quy tắc số thực

Double boxedNaN1 = Double.valueOf(Double.NaN);
Double boxedNaN2 = Double.valueOf(Double.NaN);
System.out.println(boxedNaN1.equals(boxedNaN2)); // true

System.out.println(+0.0 == -0.0); // true với primitive double
System.out.println(Double.valueOf(+0.0).equals(Double.valueOf(-0.0))); // false
~~~

Những trường hợp này cho thấy `equals` là **hợp đồng của lớp**; không mặc định mọi phương thức `equals` có cùng quy tắc với phép so sánh số học.

## 6. Liên hệ `equals` và `hashCode` trong Collections

Nhiều cấu trúc dữ liệu như `HashMap` và `HashSet` dựa trên `equals` kết hợp với `hashCode` để nhận diện các khóa hoặc phần tử tương đương về giá trị. Chúng không yêu cầu hai khóa là cùng một đối tượng theo `==`.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> names = new HashMap<Integer, String>();
names.put(Integer.valueOf(1000), "Đơn hàng đã xác nhận");

String result = names.get(Integer.valueOf(1000));
System.out.println(result); // Đơn hàng đã xác nhận
~~~

Nếu tự xây dựng kiểu dữ liệu đại diện cho giá trị, khi ghi đè `equals` cần ghi đè `hashCode` nhất quán: **hai đối tượng bằng nhau theo `equals` phải có cùng `hashCode`**. Với một lớp bất biến đơn giản:

~~~java
final class Coordinate {
    private final int x;
    private final int y;

    Coordinate(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true; // Cùng tham chiếu: chắc chắn bằng nhau
        }
        if (!(obj instanceof Coordinate)) {
            return false;
        }
        Coordinate other = (Coordinate) obj;
        return x == other.x && y == other.y; // So sánh giá trị primitive
    }

    @Override
    public int hashCode() {
        int result = 17;
        result = 31 * result + x;
        result = 31 * result + y;
        return result;
    }
}
~~~

Ở đây `this == obj` được dùng **đúng mục đích** để nhận diện cùng đối tượng; `x == other.x` và `y == other.y` cũng đúng vì các trường đều là `int`. Chính `equals` kết hợp các phép kiểm tra ấy để định nghĩa “hai tọa độ có cùng giá trị”.

Nếu đối tượng dùng làm khóa của `HashMap`, nên ưu tiên trạng thái bất biến để không làm thay đổi `hashCode` trong lúc đối tượng đang nằm trong cấu trúc băm.

## 7. Khi nào `==` vẫn là lựa chọn phù hợp?

| Nhu cầu | Cách dùng nên chọn | Lý do |
|---|---|---|
| So sánh hai `int`, `long`, `char`, `boolean` | `==` | Hai giá trị nguyên thủy |
| So sánh hai `Integer` có thể khác đối tượng | `a.equals(b)` nếu `a` chắc chắn khác `null` | Kiểm tra giá trị theo wrapper |
| So sánh hai wrapper có thể `null` | `Objects.equals(a, b)` (Java 7+) | Xử lý `null` an toàn |
| Kiểm tra một tham chiếu có `null` | `a == null` | Không gây unboxing |
| Kiểm tra hai biến có trỏ đúng cùng một đối tượng | `a == b` | Danh tính tham chiếu là mục đích thật |
| So sánh các hằng `enum` cùng loại | `status == Status.READY` | Mỗi hằng enum là một đối tượng duy nhất |
| So sánh nội dung `String` | `a.equals(b)` hoặc `Objects.equals(a, b)` | So sánh ký tự theo định nghĩa `String.equals` |

Lớp bao số của Java hiện đại được xem là **value-based**: lập trình viên nên đối xử với hai instance có giá trị bằng nhau như có thể thay thế cho nhau. Tránh sử dụng danh tính wrapper cho logic, và không dùng wrapper làm đối tượng khóa trong `synchronized`.

## 8. Các lỗi dễ gặp và cách sửa

**Lỗi 1: So sánh ID dạng `Integer` bằng `==`.**

~~~java
Integer expectedId = 1000;
Integer actualId = 1000;

// Sai mục đích:
// if (expectedId == actualId) { ... }

// Đúng khi hai ID không null:
if (expectedId.equals(actualId)) {
    System.out.println("Khớp ID");
}
~~~

**Lỗi 2: So sánh wrapper với primitive mà quên `null`.**

~~~java
Integer attempts = null;

// Có nguy cơ NPE:
// if (attempts == 0) { ... }

// Chỉ so sánh giá trị khi khác null:
if (attempts != null && attempts == 0) {
    System.out.println("Chưa có lần thử");
}
~~~

**Lỗi 3: Dùng `equals` để so sánh giá trị của hai lớp wrapper khác nhau.**

~~~java
Integer items = 5;
Long target = 5L;

// items.equals(target) luôn false dù hai giá trị số trông giống nhau.
boolean sameQuantity = items.longValue() == target.longValue();
~~~

Cách sửa lỗi 3 chỉ phù hợp nếu việc quy đổi sang `long` bảo toàn được ý nghĩa dữ liệu và đã kiểm tra `null`. Tốt hơn hết, khi có thể, hãy chuẩn hóa kiểu dữ liệu tại nơi tạo biến.

## 9. Tự kiểm tra

Cho đoạn mã:

~~~java
Integer a = 25;
Integer b = 25;
Integer c = 1000;
Integer d = 1000;
int primitive = 1000;
Integer missing = null;
~~~

1. `a == b` có kết quả gì?
2. `c.equals(d)` có kết quả gì?
3. Có được dùng `c == d` để xác nhận hai số bằng nhau không?
4. `c == primitive` có kết quả gì?
5. `missing == null` và `missing == 0` khác nhau thế nào?
6. `Objects.equals(missing, null)` có kết quả gì trong Java 7+?

**Đáp án và giải thích:**

1. `true`: boxing hằng `25` thuộc phạm vi bảo đảm dùng chung đối tượng.
2. `true`: hai `Integer` có cùng giá trị `1000`.
3. Không: `==` kiểm tra danh tính đối tượng; với `1000` không được bảo đảm hai tham chiếu giống nhau.
4. `true`: `c` được unbox thành `int` rồi so sánh `1000 == 1000`.
5. `missing == null` trả về `true` và an toàn; `missing == 0` cố unbox `null` nên ném `NullPointerException`.
6. `true`: hai toán hạng đều là `null` và được xử lý an toàn.

### Ghi nhớ để áp dụng trong Java hiện đại

Khi đọc một phép so sánh, hãy xác định **kiểu thực của từng toán hạng trước**. Với primitive, `==` thường so sánh giá trị. Với tham chiếu, `==` so sánh danh tính; `equals` so sánh theo quy tắc do lớp định nghĩa. Khi boxing/unboxing xuất hiện, hãy chủ động xử lý `null` và không phụ thuộc vào wrapper cache. Đó là nền tảng để viết điều kiện chính xác và dùng đúng các collection dựa trên `equals/hashCode`.
