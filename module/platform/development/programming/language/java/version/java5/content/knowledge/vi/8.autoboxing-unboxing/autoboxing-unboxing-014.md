# Lựa chọn kiểu nguyên thủy hoặc lớp bao theo hợp đồng dữ liệu

## 1. Vấn đề cần giải quyết

Trong Java, một giá trị số lượng có thể được biểu diễn bằng `int` hoặc `Integer`; một cờ trạng thái có thể là `boolean` hoặc `Boolean`. Hai cách viết này có cùng miền **giá trị thông thường** nhưng khác nhau ở **hợp đồng dữ liệu**: kiểu nguyên thủy luôn có một giá trị, còn lớp bao là tham chiếu có thể mang giá trị `null`. Java 5 đưa vào *autoboxing* và *unboxing* để chuyển đổi thuận tiện giữa hai nhóm kiểu, nhưng việc chuyển đổi tự động không xóa đi khác biệt đó.

Trong module `JAVA_VERSION_JAVA5`, kiến thức này kết nối trực tiếp với generics, collections, API chuẩn và xử lý dữ liệu trong ứng dụng Java hiện đại. Quyết định đúng phải bắt đầu từ ý nghĩa của dữ liệu ở từng ranh giới: một trường bắt buộc hay tùy chọn, giá trị nào hợp lệ, khi nào thiếu dữ liệu là lỗi, và đối tượng nhận dữ liệu sẽ xử lý `null` ra sao.

Sau bài học, bạn có thể:

- Chọn primitive hay wrapper dựa trên tính bắt buộc, khả năng `null`, cách sử dụng và chi phí chuyển đổi.
- Phân biệt **chưa cung cấp**, **có giá trị**, **giá trị bằng 0/false** và **được gửi `null`**, khi hợp đồng yêu cầu.
- Xác định những vị trí Java tự boxing/unboxing và tránh lỗi `NullPointerException`, so sánh sai hoặc chi phí cấp phát không cần thiết.
- Thiết kế lớp nhận dữ liệu, lớp miền nghiệp vụ và API collections theo một quy tắc nhất quán.

## 2. Primitive và wrapper biểu diễn điều gì?

| Kiểu nguyên thủy | Lớp bao tương ứng | Ví dụ ý nghĩa trong hợp đồng |
| --- | --- | --- |
| `byte` | `Byte` | Giá trị nguyên nhỏ; wrapper có thể biểu thị chưa có giá trị |
| `short` | `Short` | Giá trị nguyên trong miền hẹp; wrapper có thể `null` |
| `int` | `Integer` | Số lượng, thứ tự, bộ đếm |
| `long` | `Long` | Mã số dạng số nguyên, thời điểm epoch, bộ đếm lớn |
| `float` | `Float` | Số thực xấp xỉ; cân nhắc yêu cầu độ chính xác |
| `double` | `Double` | Số thực xấp xỉ dùng trong tính toán |
| `char` | `Character` | Một đơn vị mã UTF-16; không tương đương một ký tự Unicode bất kỳ |
| `boolean` | `Boolean` | Cờ đúng/sai; wrapper có thể biểu diễn trạng thái chưa biết |

**Kiểu nguyên thủy** lưu trực tiếp giá trị thuộc miền của kiểu. Biến trường primitive có giá trị mặc định như `0` hoặc `false` khi được khởi tạo mặc định trong đối tượng; biến cục bộ thì phải được gán trước khi đọc. Primitive không bao giờ chứa `null`.

**Lớp bao** như `Integer` và `Boolean` là các đối tượng bất biến. Biến mang kiểu lớp bao là một tham chiếu, vì vậy có thể bằng `null`. `null` biểu thị sự thiếu vắng tham chiếu; còn nó có nghĩa nghiệp vụ là “chưa biết”, “chưa nhập”, “không áp dụng” hay “không hợp lệ” thì phải do hợp đồng xác định.

~~~java
int quantity = 0;          // Có giá trị hợp lệ về mặt kiểu: 0
Integer supplied = null;   // Chưa có giá trị Integer
boolean enabled = false;   // Một giá trị boolean xác định
Boolean approved = null;   // Chưa có kết luận true/false
~~~

**Điểm mấu chốt:** `0` không đồng nghĩa `null`; `false` không đồng nghĩa `null`. Ví dụ, số sản phẩm trong kho bằng `0` là một sự thật, còn số lượng chưa được đồng bộ từ nguồn ngoài là dữ liệu chưa biết. Gộp cả hai vào `0` sẽ làm sai báo cáo và các quyết định kinh doanh.

## 3. Quy tắc lựa chọn theo hợp đồng dữ liệu

Không có quy tắc “luôn dùng primitive” hoặc “luôn dùng wrapper”. Hãy xác định ràng buộc dữ liệu trước rồi mới chọn kiểu.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Giá trị luôn tồn tại sau khi đối tượng hợp lệ, chẳng hạn số lượng đơn hàng đã kiểm tra | `int`, `long`, `boolean` | Trạng thái đối tượng gọn và không phải kiểm tra `null` mỗi lần sử dụng |
| Dữ liệu đầu vào có thể thiếu hoặc nguồn dữ liệu cho phép `NULL` | `Integer`, `Long`, `Boolean` | Giữ được sự khác biệt giữa giá trị thật và không có giá trị |
| Trường bắt buộc ở API, nhưng cần **phát hiện trường chưa gửi** trong giai đoạn nhận yêu cầu | Wrapper kèm kiểm tra bắt buộc | `int` có thể nhận mặc định `0` tùy bộ giải mã, làm mất dấu hiệu vắng mặt |
| Phần tử của `List`, giá trị của `Map` hoặc tham số kiểu generics | Lớp bao, ví dụ `List<Integer>` | Generics thông thường yêu cầu kiểu tham chiếu, không dùng `List<int>` |
| Vòng lặp tính toán, mảng số lớn, xử lý nhiều phần tử | Primitive, `int[]`, `long[]`, `IntStream`/`LongStream` khi phù hợp | Giảm số đối tượng và thao tác boxing |
| Một kết quả số có thể không tồn tại | `OptionalInt`/`OptionalLong`/`OptionalDouble` cho kiểu trả về phù hợp, hoặc quy ước API rõ ràng | Biểu diễn sự vắng mặt tường minh mà không cần bọc mỗi giá trị vào wrapper |
| Bộ đếm được cập nhật từ nhiều luồng | `AtomicInteger`/`AtomicLong` hoặc giải pháp đồng bộ thích hợp | Wrapper bất biến và boxing không làm phép tăng trở thành an toàn luồng |
| Tiền tệ hoặc đại lượng thập phân cần chính xác | `BigDecimal` với quy định precision/scale/rounding | `double` và `Double` đều có sai số biểu diễn nhị phân |

Các lựa chọn trong bảng là định hướng thiết kế, không thay thế yêu cầu của thư viện/framework cụ thể. Chẳng hạn, một ORM có thể quy định kiểu ánh xạ khác nhau; hợp đồng cơ sở dữ liệu (`NULL`/`NOT NULL`) và cách ORM xử lý phải thống nhất với kiểu Java.

### 3.1. Trường bắt buộc

Khi yêu cầu nghiệp vụ nói “đơn hàng hợp lệ luôn có số lượng từ 1 trở lên”, một đối tượng miền nghiệp vụ nên lưu `int quantity` **sau khi đã xác thực**. Điều này biến quy tắc bắt buộc thành bất biến của đối tượng, giúp mã xử lý bên trong không lan truyền `null`.

Tuy nhiên, ở biên nhận dữ liệu (JSON, biểu mẫu, cơ sở dữ liệu, thông điệp), dùng `Integer` có thể cần thiết để biết trường đầu vào chưa có. Sau bước kiểm tra, chuyển sang `int`. Dùng `int` ngay ở DTO có nguy cơ bỏ qua một trường bị thiếu nếu bộ giải mã gán mặc định `0`; hành vi cụ thể phụ thuộc bộ giải mã và cấu hình.

### 3.2. Trường tùy chọn hoặc chưa biết

`Boolean newsletterConsent` có thể có ba trạng thái: `true` (đồng ý), `false` (từ chối), `null` (chưa trả lời). Nếu dùng `boolean`, trạng thái chưa trả lời dễ bị biến thành `false`. Chỉ chọn `Boolean` khi trạng thái thứ ba thực sự có ý nghĩa và mọi nơi sử dụng đều xử lý nó.

Trong thực tế, ba trạng thái có thể vẫn chưa đủ. Với một API cập nhật từng phần (PATCH), **trường không xuất hiện**, **trường xuất hiện với `null`** và **trường xuất hiện với một giá trị** có thể là ba thao tác khác nhau. Một thuộc tính `Integer` đơn lẻ thường không phân biệt được “vắng mặt” với “đã gửi `null`” sau khi giải mã. Cần thêm thông tin về sự hiện diện của trường, một kiểu trạng thái riêng hoặc cơ chế patch của framework.

### 3.3. Kiểu và ràng buộc nghiệp vụ là hai lớp khác nhau

`int` bảo đảm có một số nguyên 32 bit, **không** bảo đảm đó là số dương. `Integer` bảo đảm dữ liệu nếu khác `null` thì nằm trong miền `int`, **không** bảo đảm trường có mặt. Cả hai đều không tự kiểm tra các ràng buộc như “lớn hơn 0”, “không vượt tồn kho” hoặc “mã khách hàng phải tồn tại”.

Trước khi thiết kế DTO hoặc entity, hãy viết hợp đồng theo dạng: **có bắt buộc không**, **có cho phép `null` không**, **miền giá trị nào hợp lệ**, **thiếu trường có khác gửi `null` không**, và **giá trị được xác thực ở đâu**.

## 4. Thiết kế rõ ranh giới: wrapper ở đầu vào, primitive trong miền nghiệp vụ

Ví dụ, API tạo dòng đơn hàng nhận một số lượng bắt buộc và lớn hơn 0. Mã sau nhận giá trị lớp bao ở ranh giới đầu vào, sau đó chuyển thành đối tượng miền nghiệp vụ với bất biến `quantity > 0`.

~~~java
public final class OrderQuantity {
    private final int value;

    private OrderQuantity(int value) {
        this.value = value;
    }

    public static OrderQuantity fromInput(Integer rawQuantity) {
        if (rawQuantity == null) {
            throw new IllegalArgumentException("quantity is required");
        }

        int quantity = rawQuantity.intValue(); // Unboxing có chủ đích sau kiểm tra
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        return new OrderQuantity(quantity);
    }

    public int getValue() {
        return value;
    }
}

class OrderQuantityDemo {
    public static void main(String[] args) {
        Integer quantityFromRequest = null; // Dữ liệu bên ngoài chưa cung cấp
        // OrderQuantity.fromInput(quantityFromRequest) sẽ từ chối rõ ràng.
        OrderQuantity valid = OrderQuantity.fromInput(Integer.valueOf(3));
        int quantityForCalculation = valid.getValue();
        System.out.println(quantityForCalculation);
    }
}
~~~

Trong ứng dụng thực, DTO có thể là một class với trường `Integer quantity` và ánh xạ JSON; kiểm tra ở biên có thể dùng Bean Validation như `@NotNull` và `@Min(1)` (khi thư viện validation thực sự được kích hoạt). Những annotation này không thay thế việc bảo vệ bất biến khi khởi tạo đối tượng miền nghiệp vụ từ các đường đi khác.

Lợi ích của cách thiết kế này:

1. Ở biên hệ thống, có thể phân biệt dữ liệu thiếu với `0` để trả lỗi đầu vào thích hợp.
2. Sau bước xác thực, những phép tính dùng `int` và không còn cần kiểm tra `null`.
3. Một quy tắc “số lượng phải dương” có một nơi thực thi, thay vì được chép lại rải rác.

Đừng lạm dụng primitive cho mọi ID hay trường số. Ví dụ, một ID do cơ sở dữ liệu tạo có thể chưa tồn tại **trước khi lưu**: `Long id = null` có ý nghĩa ở đối tượng nhận/lưu dữ liệu. Sau khi ID bắt buộc phải tồn tại, API trả về `long` hoặc một kiểu giá trị riêng có thể rõ hơn. Đó là hai giai đoạn hợp đồng khác nhau.

## 5. Boxing và unboxing diễn ra ở đâu?

*Autoboxing* chuyển primitive sang wrapper; *unboxing* lấy giá trị primitive từ wrapper. Trình biên dịch có thể chèn chuyển đổi trong phép gán, truyền tham số, trả kết quả, phép toán, so sánh và biểu thức điều kiện.

~~~java
int base = 7;
Integer boxed = base;       // Autoboxing: về bản chất tương tự Integer.valueOf(base)
int restored = boxed;       // Unboxing: tương tự boxed.intValue()

Integer extra = 2;
int total = base + extra;   // extra được unbox để cộng
boolean enough = extra > 1; // extra được unbox để so sánh với int
~~~

Khi wrapper bằng `null`, bất kỳ unboxing nào cần giá trị primitive đều ném `NullPointerException`.

~~~java
Integer missing = null;

// int a = missing;             // NullPointerException
// int b = missing + 1;         // NullPointerException
// boolean c = missing > 0;     // NullPointerException
// boolean d = missing == 0;    // NullPointerException

int safe = (missing != null) ? missing.intValue() : 0;
~~~

Dòng cuối **chỉ phù hợp** nếu hợp đồng quy định rằng “không có giá trị” phải được thay bằng `0`. Nếu thiếu giá trị là lỗi hoặc là trạng thái riêng, dùng giá trị mặc định sẽ che mất lỗi. Khi đầu vào bắt buộc, tốt hơn nên báo lỗi rõ ràng trước khi unbox.

Một trường hợp dễ bỏ sót là toán tử ba ngôi: kết hợp một nhánh primitive `int` với một nhánh `Integer` có thể khiến biểu thức phải unbox nhánh wrapper.

~~~java
boolean chooseDefault = false;
Integer maybe = null;
// int result = chooseDefault ? 1 : maybe; // NPE khi chọn nhánh maybe
~~~

Để giữ ý nghĩa “có thể không có giá trị”, xác định kiểu đầu ra và rẽ nhánh tường minh, thay vì để cơ chế tự ép kiểu quyết định hợp đồng.

## 6. So sánh giá trị: đừng nhầm bằng nhau với cùng đối tượng

Với hai primitive như `int a` và `int b`, toán tử `==` so sánh giá trị. Với hai wrapper như `Integer a` và `Integer b`, `==` so sánh **tham chiếu** khi hai toán hạng đều là kiểu tham chiếu. Giá trị được cache ở một số trường hợp boxing có thể làm phép so sánh tham chiếu trông như đúng, nhưng không phải hợp đồng so sánh giá trị mà ứng dụng nên dựa vào.

~~~java
Integer left = Integer.valueOf(1000);
Integer right = Integer.valueOf(1000);

boolean sameObject = (left == right);     // So sánh tham chiếu; không dùng kiểm tra giá trị
boolean sameValue = left.equals(right);   // true
~~~

Nếu có khả năng `null`, `left.equals(right)` vẫn có thể ném `NullPointerException` khi `left == null`. Dùng `Objects.equals(left, right)` (Java hiện đại) để so sánh giá trị có xử lý `null`:

~~~java
import java.util.Objects;

Integer a = null;
Integer b = null;
boolean bothMissing = Objects.equals(a, b); // true
~~~

`Objects.equals(null, null)` trả về `true`, nhưng không có nghĩa hai bản ghi thiếu dữ liệu phải được xem là tương đương về nghiệp vụ. Quy tắc so sánh vẫn phải do hợp đồng định nghĩa.

## 7. Collections và generics: lớp bao là cần thiết

Generics thông thường trong Java sử dụng kiểu tham chiếu làm đối số kiểu. Vì vậy:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> quantities = new ArrayList<>();
quantities.add(3);            // Boxing int thành Integer
int first = quantities.get(0); // Unboxing Integer thành int
// List<int> invalid;          // Không hợp lệ
~~~

Một `List<Integer>` có thể mang phần tử `null` nếu implementation cho phép. Không được mặc định rằng mọi collection đều chấp nhận `null`: một số collection hoặc factory của Java hiện đại từ chối giá trị này. Ví dụ, `List.of(null)` ném `NullPointerException`.

Với `Map<K, Integer>`, kết quả `map.get(key)` có thể bằng `null` khi không tìm thấy khóa hoặc khi implementation cho phép ánh xạ khóa sang `null`. Nếu hợp đồng phải phân biệt hai trường hợp, kiểm tra thêm `containsKey(key)` hoặc dùng cấu trúc dữ liệu phù hợp.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<>();
stock.put("A", 0);

Integer known = stock.get("A");   // 0: mặt hàng A có tồn kho bằng 0
Integer unknown = stock.get("B"); // null: chưa có ánh xạ cho B

if (unknown == null) {
    // Xử lý tình huống chưa có dữ liệu, không tự suy diễn là hết hàng.
}
~~~

Nếu xử lý tập dữ liệu số lớn mà không cần đối tượng, mảng primitive như `int[]` thường thích hợp hơn `Integer[]` hoặc `List<Integer>`. Những thao tác luồng hỗ trợ primitive như `IntStream`, `LongStream` và `DoubleStream` (các API được bổ sung sau Java 5, còn áp dụng hiện nay) cũng giúp tránh boxing khi không cần thiết.

## 8. Chi phí thực thi và các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “`Integer` luôn tốt hơn vì là object.” | Wrapper cần khi hợp đồng cho phép `null` hoặc API yêu cầu kiểu tham chiếu; primitive thường thích hợp cho dữ liệu bắt buộc và tính toán số lượng lớn. |
| “Autoboxing khiến primitive và wrapper hoàn toàn tương đương.” | Cơ chế chuyển đổi chỉ làm cú pháp tiện hơn; `null`, so sánh tham chiếu và chi phí boxing vẫn tồn tại. |
| “Trường `int` luôn bảo đảm phía client đã gửi số.” | Bộ giải mã có thể gán `0` cho trường thiếu; phải xác thực sự hiện diện nếu hợp đồng yêu cầu. |
| “`Integer` tự bảo vệ khỏi lỗi null.” | Wrapper có thể `null` và ném NPE khi unbox, thực hiện phép toán hoặc gọi phương thức trên tham chiếu null. |
| “Đổi `int` sang `Integer` sẽ sửa lỗi tràn số.” | Cả hai có cùng miền giá trị 32 bit; muốn kiểm tra tràn số phải dùng phép toán có kiểm tra hoặc kiểu dữ liệu rộng hơn phù hợp. |
| “Chuyển `int` thành `Integer` giúp phép tăng `++` an toàn luồng.” | `Integer` bất biến; thao tác đọc, tăng và ghi lại vẫn không nguyên tử. Với bộ đếm chia sẻ, cân nhắc `AtomicInteger`, `LongAdder` hoặc đồng bộ. |

Boxing có thể tạo hoặc tái sử dụng đối tượng tùy giá trị và cách thực thi. Trong vòng lặp lớn, tập dữ liệu nhiều phần tử hoặc đường xử lý nóng, các wrapper có thể gây tốn bộ nhớ, thêm dereference và tăng công việc cho garbage collector. Vì vậy:

- Dùng primitive cho biến tính toán và mảng số khi không cần `null`.
- Giữ wrapper tại ranh giới collection/generic, API nullable hoặc cơ sở dữ liệu khi hợp đồng yêu cầu.
- Đánh giá bằng profiler/benchmark đáng tin cậy trước khi tối ưu hóa chi tiết; compiler/JIT có thể tối ưu một số boxing.
- Không tạo wrapper bằng constructor cũ như `new Integer(...)`; dùng autoboxing hoặc `Integer.valueOf(...)` khi cần một wrapper một cách tường minh.

Ngoài ra, nếu nhận `Long` rồi cần thu hẹp thành `int`, ép kiểu không có kiểm tra có thể mất dữ liệu:

~~~java
Long externalCount = Long.valueOf(3_000_000_000L);
// int truncated = externalCount.intValue(); // Mất phần giá trị cao
// int checked = Math.toIntExact(externalCount.longValue());
// Dòng trên ném ArithmeticException, tránh âm thầm cắt số.
~~~

`Math.toIntExact` có từ Java 8 và phù hợp trong Java hiện đại. Việc chọn `Integer` hay `int` không thay thế bước kiểm tra miền số, độ chính xác hoặc ràng buộc nghiệp vụ.

## 9. Quy trình quyết định khi thiết kế trường dữ liệu

Khi thêm một trường mới vào DTO, entity, phương thức public hoặc mô hình miền nghiệp vụ, có thể đi theo các bước sau:

1. **Viết ý nghĩa của trạng thái vắng mặt.** Giá trị có luôn tồn tại không? Nếu thiếu, là lỗi, trạng thái “chưa biết”, hay một yêu cầu không cập nhật?
2. **Xác định biên dữ liệu.** Dữ liệu có đến từ HTTP/JSON, DB, message, cấu hình, thư viện hoặc tính toán trong bộ nhớ không? Biên đó phân biệt “thiếu trường” và `null` bằng cơ chế nào?
3. **Chọn kiểu tại biên.** Dùng wrapper nếu cần giữ `null`; bổ sung cơ chế theo dõi sự hiện diện nếu còn cần phân biệt trường vắng mặt với `null` tường minh.
4. **Xác thực trước chuyển đổi.** Kiểm tra bắt buộc, miền hợp lệ, đơn vị, giá trị mặc định được phép; báo lỗi đúng nguyên nhân.
5. **Chọn kiểu trong phần lõi.** Nếu bất biến bảo đảm có giá trị, dùng primitive. Nếu trạng thái “chưa có” là nghiệp vụ hợp lệ, giữ một biểu diễn tùy chọn rõ ràng.
6. **Rà soát các điểm sử dụng.** Kiểm tra phép toán, `==`, generic/collection, deserialize/serialize, DB `NULL`, chuyển đổi kiểu số và mã chạy đồng thời.

### Ví dụ đối chiếu các hợp đồng

| Trường | Hợp đồng | Thiết kế tham khảo |
| --- | --- | --- |
| `OrderLine.quantity` | Bắt buộc, nguyên dương sau khởi tạo | `int` và xác thực ở constructor/factory |
| `CreateOrderRequest.quantity` | Bắt buộc nhưng dữ liệu client có thể thiếu | `Integer` tại biên, báo lỗi khi `null`, rồi chuyển sang `int` |
| `Customer.newsletterConsent` | Có thể chưa được hỏi/chưa trả lời | `Boolean` với quy định rõ cho ba trạng thái |
| `InventorySnapshot.lastKnownCount` | Nguồn chưa trả kết quả có nghĩa khác số 0 | `Integer` hoặc một kiểu trạng thái diễn đạt rõ nguyên nhân |
| `Statistics.totalRequests` | Tổng số luôn tồn tại, bắt đầu ở 0 | `long`; dùng cơ chế atomic/đồng bộ khi cập nhật đồng thời |
| `Price.amount` | Giá tiền chính xác theo đơn vị tiền tệ | `BigDecimal` với quy tắc làm tròn và scale cụ thể |

## 10. Bài tập áp dụng

Giả sử một dịch vụ nhận thông điệp tạo đơn hàng có `quantity` bắt buộc lớn hơn 0, `giftWrap` tùy chọn với mặc định là `false`, và `discountPercent` có thể “chưa được xác định”. Hãy quyết định kiểu dữ liệu ở lớp nhận yêu cầu và ở lớp xử lý nghiệp vụ.

Một phương án có thể kiểm chứng:

- Ở DTO nhận dữ liệu, `Integer quantity` giúp phát hiện thiếu số lượng; ở đối tượng miền đã kiểm tra, dùng `int quantity`. Nếu `quantity == null` hoặc `quantity <= 0`, từ chối yêu cầu.
- Với `giftWrap`, nếu hợp đồng chính thức nói thiếu trường đồng nghĩa không gói quà, có thể chuẩn hóa sang `boolean giftWrap` sau bước giải mã. Nếu cần phân biệt “chưa chọn” với “không”, giữ `Boolean` và xử lý trạng thái thứ ba.
- Với `discountPercent`, một lớp bao như `Integer` biểu diễn “chưa có phần trăm” nếu phần trăm là số nguyên; tuy nhiên cần kiểm tra miền (ví dụ 0–100). Nếu chiết khấu cần phần trăm thập phân chính xác, dùng `BigDecimal` cùng định nghĩa scale và cách làm tròn.

Tự kiểm tra thêm: nếu API chuyển sang PATCH và muốn **bỏ qua trường không được gửi**, **xóa giá trị khi gửi `null`**, và **cập nhật khi gửi số**, một `Integer` đơn lẻ có đủ biểu diễn ba trạng thái sau giải mã không? Câu trả lời là **không** trong trường hợp thông tin “field có hiện diện” bị mất; cần bổ sung cơ chế biểu diễn sự hiện diện.

## 11. Ghi nhớ khi đưa vào dự án

Chọn kiểu dữ liệu là quyết định về **hợp đồng**, không chỉ về cú pháp. Primitive phù hợp với dữ liệu luôn tồn tại và đã được xác thực; wrapper phù hợp khi cần một tham chiếu có thể `null` hoặc khi generics yêu cầu. Autoboxing/unboxing hỗ trợ kết nối hai miền nhưng có thể âm thầm tạo NPE, khác biệt so sánh và chi phí xử lý. Hãy chuyển đổi tại ranh giới sau khi xác thực, giữ rõ ý nghĩa của thiếu dữ liệu và áp dụng quy tắc nhất quán qua API, miền nghiệp vụ và lưu trữ.
