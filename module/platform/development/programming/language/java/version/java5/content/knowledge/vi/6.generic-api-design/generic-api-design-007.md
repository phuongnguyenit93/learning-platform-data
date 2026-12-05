# Hạn chế wildcard ở kiểu trả về khi làm API khó sử dụng

## 1. Vấn đề thiết kế API

Generics và wildcard được đưa vào Java 5 để biểu diễn quan hệ kiểu an toàn ngay khi biên dịch. Trong Java hiện đại, các kiểu như `List<T>`, `Collection<? extends T>` và `Comparator<? super T>` vẫn là nền tảng của API Collections, Stream và nhiều thư viện. Tuy nhiên, **vị trí đặt wildcard ảnh hưởng trực tiếp đến trải nghiệm của người gọi API**.

Hãy so sánh hai phương thức:

```java
List<Integer> getScores();
List<? extends Number> getScoresAsNumbers();
```

Với phương thức thứ nhất, người dùng biết chính xác mỗi phần tử là `Integer`. Với phương thức thứ hai, người dùng chỉ biết danh sách có **một kiểu phần tử chưa xác định nhưng là `Number` hoặc kiểu con của nó**. Thông tin này đủ để đọc giá trị dưới dạng `Number`, song không đủ để thêm một `Number` bất kỳ hoặc gán kết quả vào `List<Number>`.

**Nguyên tắc thiết kế:** Tránh dùng wildcard trong kiểu trả về **khi API có thể cung cấp một kiểu cụ thể và rõ ràng hơn**. Wildcard thường hữu ích ở **tham số đầu vào** để chấp nhận nhiều loại đối số, nhưng ở kiểu trả về, nó khiến mỗi người gọi phải giải quyết kiểu chưa biết. Đây là lời khuyên thiết kế API, không phải quy tắc cấm của ngôn ngữ.

Sau bài học, bạn cần phân biệt được tác động của `?`, `? extends T` và `? super T` ở kiểu trả về; lựa chọn giữa `List<T>`, kiểu trả về cụ thể, phương thức generic và wildcard; đồng thời biết những trường hợp wildcard ở kết quả vẫn hợp lý.

## 2. Kiểu trả về là hợp đồng dành cho người gọi

Khi công khai một phương thức, bạn đang hứa với người dùng API:

- Họ có thể **đọc** giá trị dưới kiểu nào?
- Họ có thể **chuyển kết quả** cho những API nào khác?
- Nếu đối tượng cho phép thay đổi, họ có thể **thêm** loại phần tử nào?
- Kết quả giữ một kiểu phần tử xác định hay một kiểu **chưa biết**?

Ví dụ:

```java
List<String> names = service.names();
String first = names.get(0);
```

Nếu `names()` trả `List<String>`, kiểu phần tử được công khai rõ. Nếu nó trả `List<?>`, lời gọi `get(0)` chỉ trả về giá trị có thể gán an toàn cho `Object`:

```java
List<?> names = service.names();
Object first = names.get(0);

// String text = names.get(0); // Lỗi biên dịch.
```

Thông tin `String` có thể vẫn đúng trong implementation, nhưng **không còn nằm trong hợp đồng kiểu** mà người gọi được phép dựa vào.

### 2.1. Nhìn nhanh mức độ sử dụng được

| Kiểu trả về | Đọc phần tử dưới kiểu | Thêm giá trị khác `null` về mặt kiểm tra kiểu | Gán thẳng cho `List<Number>`? |
| --- | --- | --- | --- |
| `List<Integer>` | `Integer` | `Integer` | Không |
| `List<Number>` | `Number` | `Number` và các kiểu con | Có |
| `List<?>` | `Object` | Không có kiểu nào bảo đảm an toàn | Không |
| `List<? extends Number>` | `Number` | Không có kiểu nào bảo đảm an toàn | Không |
| `List<? super Integer>` | `Object` | `Integer` | Không |

Lưu ý: `add(...)` **hợp lệ về kiểu** chưa chắc chạy thành công. Một `List<Number>` có thể là danh sách không thể chỉnh sửa; khi đó `add` vẫn có thể ném `UnsupportedOperationException` lúc chạy. Kiểu phần tử và quyền thay đổi đối tượng là hai hợp đồng khác nhau.

## 3. Trường hợp khó dùng nhất: trả về `List<?>`

Giả sử một kho dữ liệu luôn chứa tên dưới dạng `String` nhưng API lại khai báo:

```java
import java.util.Arrays;
import java.util.List;

final class NameService {
    List<?> names() {
        return Arrays.asList("An", "Bình");
    }
}
```

Mã gọi:

```java
NameService service = new NameService();
List<?> result = service.names();

Object first = result.get(0); // Hợp lệ.

// List<String> names = service.names(); // Lỗi biên dịch.
// String name = result.get(0);          // Lỗi biên dịch.
// result.add("Chi");                    // Lỗi biên dịch.
```

Vấn đề không nằm ở dữ liệu thực tế: các phần tử đúng là chuỗi. Vấn đề là **API chỉ tiết lộ rằng phần tử thuộc một kiểu tham chiếu chưa biết**. Mỗi người gọi muốn sử dụng chúng như `String` sẽ phải tìm cách khôi phục thông tin kiểu hoặc viết mã xử lý `Object`.

Nếu dịch vụ có thể cam kết luôn trả về tên dạng chuỗi, hãy công bố đúng hợp đồng:

```java
final class NameService {
    List<String> names() {
        return List.of("An", "Bình");
    }
}
```

`List.of` có từ Java 9 và tạo danh sách không thể chỉnh sửa. Với Java 8, có thể dùng `Collections.unmodifiableList(...)` hoặc `Collections.singletonList(...)` tùy bài toán. Cách chọn cấu trúc dữ liệu không làm thay đổi bài học chính: kiểu trả về `List<String>` cho người gọi biết đúng kiểu phần tử.

### Khi `List<?>` thực sự có nghĩa

Nếu một công cụ chỉ lưu tập hợp có kiểu phần tử **không xác định** và công khai việc xử lý độc lập với kiểu phần tử, `List<?>` có thể là lời hứa trung thực:

```java
static int countElements(List<?> values) {
    return values.size();
}
```

Ở đây `List<?>` là **tham số đầu vào**: hàm đếm chấp nhận `List<String>`, `List<Integer>` hay bất kỳ danh sách nào. Đó là tình huống wildcard thường phát huy tác dụng. Một API **trả về** `List<?>` vẫn hợp lệ nếu kiểu phần tử thực sự không thể hoặc không nên được công khai, nhưng cần chấp nhận rằng người gọi chỉ biết chắc `Object` khi đọc.

## 4. Trả về `List<? extends Number>`: đọc thuận, ghi khó

Giả sử một nguồn điểm số có thể được triển khai bằng `List<Integer>` hoặc `List<Double>`:

```java
import java.util.List;

interface ScoreSource {
    List<? extends Number> scores();
}
```

Mã gọi có thể đọc:

```java
ScoreSource source = () -> List.of(1, 2, 3);
List<? extends Number> scores = source.scores();

Number first = scores.get(0);
double value = first.doubleValue();
```

Nhưng người gọi không biết chính xác kiểu phần tử bên dưới wildcard:

```java
// scores.add(Integer.valueOf(10)); // Lỗi biên dịch.
// scores.add(Double.valueOf(8.5)); // Lỗi biên dịch.
// List<Number> copy = scores;       // Lỗi biên dịch.
```

Lý do: một `List<? extends Number>` có thể thực sự là `List<Integer>`. Cho phép thêm `Double` sẽ phá vỡ hợp đồng kiểu của danh sách đó. Tương tự, nếu thực tế là `List<Double>`, không thể thêm `Integer`. **Một phần tử đọc ra bảo đảm là `Number`, nhưng một phần tử đưa vào phải khớp với kiểu con chưa biết.**

### 4.1. Lỗi lan sang lời gọi API khác

Giả sử một phương thức nhận chính xác `List<Number>`:

```java
static void processNumbers(List<Number> values) {
    for (Number value : values) {
        System.out.println(value.doubleValue());
    }
}

List<? extends Number> scores = source.scores();

// processNumbers(scores); // Lỗi: List<? extends Number> không là List<Number>.
```

Một cách xử lý **tại phía gọi** là tạo bản sao có kiểu phần tử công khai:

```java
List<Number> ownedCopy = new ArrayList<>(scores);
processNumbers(ownedCopy);
ownedCopy.add(9.5); // Có thể thêm vì đây là ArrayList<Number> riêng.
```

Ví dụ cần `import java.util.ArrayList;`. Bản sao có chi phí thời gian/bộ nhớ theo số phần tử. Nếu rất nhiều người gọi phải tự sao chép hoặc ép kiểu chỉ để sử dụng kết quả, chữ ký của API nên được xem xét lại.

### 4.2. Sửa tại phía tham số đầu vào khi phù hợp

Nếu `processNumbers` **chỉ đọc**, hợp đồng của chính phương thức đó có thể linh hoạt hơn:

```java
static void processNumbers(List<? extends Number> values) {
    for (Number value : values) {
        System.out.println(value.doubleValue());
    }
}
```

Lúc này nó nhận được `List<Number>`, `List<Integer>`, `List<Double>` và cả `List<? extends Number>`. Wildcard ở **tham số đầu vào** rất hữu ích vì nó mở rộng loại dữ liệu được phép truyền vào mà không làm mơ hồ loại kết quả mà hàm trả về.

Nếu phương thức cần thêm các `Number` mới, không thể thay chữ ký đầu vào thành `? extends Number` rồi vẫn thêm tùy ý; nhu cầu đọc/ghi thực tế quyết định chữ ký phù hợp.

## 5. Trả về `List<? super Integer>`: thêm được, đọc chỉ chắc chắn `Object`

Wildcard giới hạn dưới có ích khi một phương thức nhận **đích để thêm dữ liệu**:

```java
static void addId(List<? super Integer> target, Integer id) {
    target.add(id);
}
```

Nhưng nếu đưa wildcard này vào kiểu trả về, người gọi phải sống với thông tin ít cụ thể hơn về phần tử đọc ra:

```java
static List<? super Integer> destination() {
    return new ArrayList<Number>();
}

List<? super Integer> result = destination();
result.add(7);            // Hợp lệ: boxing thành Integer.
Object item = result.get(0); // Chỉ chắc chắn Object.

// Integer id = result.get(0); // Lỗi biên dịch.
// Number n = result.get(0);   // Lỗi biên dịch.
```

`? super Integer` có thể biểu diễn `Integer`, `Number` hoặc `Object`. Một danh sách kiểu `Object` có thể đã chứa cả chuỗi và đối tượng khác, nên không thể mặc định mọi phần tử đọc ra đều là số.

Nếu phương thức thật sự trả về một danh sách `Number` thì `List<Number>` thường nói rõ hơn hợp đồng; nếu trả về danh sách `Integer` thì dùng `List<Integer>`. Việc đưa `? super Integer` vào kiểu trả về chỉ nên thực hiện khi khả năng nhận `Integer` nhưng không biết chính xác kiểu phần tử là **một phần có chủ đích của hợp đồng**.

## 6. PECS hữu ích nhất ở chiều dữ liệu đi vào API

**PECS** là nguyên tắc *Producer Extends, Consumer Super*:

- `? extends T` khi tham số là **nguồn** mà phương thức cần đọc giá trị như `T`.
- `? super T` khi tham số là **đích** mà phương thức cần thêm giá trị kiểu `T`.
- `?` khi phương thức chỉ quan tâm những thao tác độc lập với kiểu phần tử.

Ví dụ một API nhận nhiều loại danh sách đầu vào nhưng vẫn có kiểu trả về chính xác:

```java
import java.util.Collection;
import java.util.List;

static double sum(Collection<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}

static <T> List<T> copyToList(Collection<? extends T> source) {
    return List.copyOf(source);
}
```

`sum` có đầu vào linh hoạt và trả về `double` rõ ràng. `copyToList` có đầu vào linh hoạt, nhưng **kiểu kết quả `List<T>` gắn với tham số kiểu `T` của phương thức**; người gọi có thể chọn ngữ cảnh kiểu mong đợi:

```java
List<Integer> ids = List.of(1, 2, 3);
List<Number> numbers = copyToList(ids);
```

`List.copyOf` có từ Java 10, trả về danh sách không thể chỉnh sửa và không cho phép phần tử `null`. Trường hợp cần hỗ trợ Java 8 có thể tạo `new ArrayList<T>(source)` rồi bao bằng `Collections.unmodifiableList(...)`. Cả hai cách đều cho phép biểu diễn kết quả bằng một kiểu có tên, thay vì buộc người gọi xử lý wildcard không cần thiết.

## 7. Khi kiểu phần tử đã biết, hãy trả về chính kiểu ấy

Một dịch vụ lưu các mã định danh dưới dạng `Integer` có thể công bố:

```java
final class IdRepository {
    private final List<Integer> ids = new ArrayList<>();

    List<Integer> ids() {
        return List.copyOf(ids);
    }
}
```

Kiểu trả về `List<Integer>` giúp người gọi viết:

```java
List<Integer> ids = repository.ids();
Integer first = ids.get(0);
```

Không cần `?`, `? extends Integer` hay ép kiểu. Cả `List<Integer>` và `List<? extends Integer>` đều cho phép đọc như `Integer`, nhưng kiểu trả về có wildcard làm hạn chế không cần thiết khả năng phối hợp với các API đòi `List<Integer>`.

**Đừng dùng wildcard chỉ để “giữ linh hoạt cho tương lai” khi hợp đồng đã xác định kiểu phần tử.** Nếu sau này nghiệp vụ thực sự chuyển từ mã số nguyên sang nhiều loại số khác, đó là thay đổi hợp đồng cần xem xét riêng, không thể bảo đảm mọi người gọi cũ vẫn đúng chỉ bằng cách thêm wildcard từ đầu.

## 8. Khi muốn công khai kiểu cha, hãy trả về `List<Number>` một cách an toàn

Trường hợp dữ liệu nội bộ là `List<Integer>` nhưng hợp đồng công khai là “danh sách các số” cần cân nhắc kỹ. Đoạn sau **không hợp lệ** vì tính bất biến của generic:

```java
List<Integer> internal = List.of(8, 9, 10);

// List<Number> exposed = internal; // Lỗi biên dịch.
```

Thay vào đó, nếu chấp nhận tạo một bản sao độc lập:

```java
List<Number> exposed = new ArrayList<>(internal);
```

Mỗi `Integer` đều là một `Number`, nên constructor `ArrayList` có thể đọc chúng từ một `Collection<? extends Number>` để xây dựng một `ArrayList<Number>`. Đây là tình huống dùng wildcard **trong tham số đầu vào của constructor** để tạo ra một kết quả có kiểu cụ thể.

Trong Java 10+ có thể chọn snapshot không thể chỉnh sửa:

```java
List<Number> exposed = List.copyOf(internal);
Number first = exposed.get(0); // Hợp lệ.

// exposed.add(11.5);
// Dòng này biên dịch, nhưng List.copyOf không cho phép sửa dữ liệu.
```

`List.copyOf` có chữ ký tổng quát tương đương `<E> List<E> copyOf(Collection<? extends E> coll)`; ngữ cảnh đích `List<Number>` giúp suy luận `E` là `Number`. Danh sách mới có hợp đồng kiểu phần tử `Number` rõ ràng; khả năng chỉnh sửa được quy định riêng bởi `List.copyOf`.

### 8.1. Đừng hứa khả năng ghi mà implementation không cung cấp

`List<Number>` cho phép biên dịch `result.add(12)`, nhưng một danh sách do `List.copyOf` tạo ra sẽ ném `UnsupportedOperationException` nếu có lời gọi thay đổi phần tử. Vì vậy tài liệu API cần nêu rõ **kết quả không thể chỉnh sửa**.

Ví dụ Javadoc:

```java
/**
 * Trả về bản chụp điểm số dưới dạng Number.
 *
 * @return danh sách không thể chỉnh sửa, không chứa null;
 *         các thay đổi về sau ở kho dữ liệu không ảnh hưởng kết quả này
 */
List<Number> numericScores() {
    return List.copyOf(storedIntegerScores);
}
```

Trong ví dụ trên, giả định `storedIntegerScores` là một trường `List<Integer>` đã khởi tạo. Không nên thay kiểu trả về thành `List<? extends Number>` chỉ để ngăn người dùng gọi `add`: đó là cách diễn đạt **ẩn kiểu phần tử**, không phải cơ chế tạo collection bất biến. Hãy tạo danh sách không thể chỉnh sửa và mô tả đúng hợp đồng runtime.

### 8.2. Cân nhắc chi phí và tính nhất quán

Việc copy có chi phí theo kích thước dữ liệu. Nếu kết quả rất lớn, thay đổi thường xuyên hoặc không nên được materialize, hãy đánh giá cấu trúc API khác như một phương thức duyệt/đọc, một view chỉ đọc với hợp đồng rõ ràng, hoặc `Stream<Number>` nếu người gọi cần xử lý theo luồng.

`Stream` không phải collection: nó thường chỉ được tiêu thụ một lần và có đặc điểm xử lý riêng. Chọn loại kết quả theo nhu cầu nghiệp vụ, không chỉ để loại bỏ cú pháp wildcard.

## 9. Nếu quan hệ kiểu đến từ tham số, dùng phương thức generic có `<T>`

Một kiểu trả về `List<T>` rất hữu ích khi `T` có **mối liên hệ thực sự với dữ liệu đầu vào**:

```java
import java.util.Collections;
import java.util.List;

public class TypedFactory {
    static <T> List<T> repeat(T value, int count) {
        return Collections.nCopies(count, value);
    }

    public static void main(String[] args) {
        List<String> words = repeat("Java", 3);
        List<Integer> numbers = repeat(7, 2);

        System.out.println(words);   // [Java, Java, Java]
        System.out.println(numbers); // [7, 7]
    }
}
```

Trong `repeat`, `T` được suy luận từ đối số `value`. Người gọi nhận `List<String>` hoặc `List<Integer>` với hợp đồng chính xác. `Collections.nCopies` trả về danh sách không thể chỉnh sửa gồm `count` vị trí tham chiếu cùng giá trị; với `count` âm nó ném `IllegalArgumentException`.

### 9.1. Tránh phương thức generic giả khi `T` không được bảo đảm

Xem ví dụ **thiết kế sai**:

```java
// VÍ DỤ PHẢN DIỆN: không nên dùng trong ứng dụng.
@SuppressWarnings("unchecked")
static <T> T unsafeFirst() {
    return (T) Integer.valueOf(42);
}

String name = unsafeFirst(); // Biên dịch, nhưng gây ClassCastException.
```

Chỉ vì phương thức khai báo `<T> T` không có nghĩa nó thực sự tạo ra mọi `T` mà người gọi mong muốn. Ở đây, đối tượng thực chất luôn là `Integer`; generic giả và cast unchecked đẩy lỗi từ compile time sang runtime.

Để an toàn, cần **nguồn thông tin đúng về `T`**: một đối số đầu vào có kiểu `T`, một callback/factory tạo `T`, một `Class<T>` dùng để kiểm tra/chuyển kiểu, hoặc một hợp đồng có thể chứng minh trả về đúng `T`. Có trường hợp đặc biệt an toàn như `Collections.emptyList()` vì danh sách rỗng không chứa phần tử sai kiểu; không nên coi mọi phương thức generic chỉ dùng `T` ở kiểu trả về đều sai.

### 9.2. Khi kiểu được người gọi chọn, phải xác thực dữ liệu

`Class<T>` có thể biểu diễn kiểu cụ thể mà người gọi yêu cầu:

```java
static <T> List<T> ofType(List<?> values, Class<T> type) {
    List<T> result = new ArrayList<>();
    for (Object value : values) {
        if (type.isInstance(value)) {
            result.add(type.cast(value));
        }
    }
    return List.copyOf(result);
}

List<?> mixed = List.of("An", 10, "Bình");
List<String> names = ofType(mixed, String.class);   // [An, Bình]
List<Integer> ids = ofType(mixed, Integer.class);   // [10]
```

`type.isInstance` và `type.cast` duy trì hợp đồng kiểu theo đối số `Class<T>`. Kết quả có kiểu `List<T>` rõ ràng; người dùng không phải đoán hoặc cast từ `List<?>`. Ví dụ dùng Java 10+ (`List.copyOf`) và bỏ qua các phần tử không thuộc kiểu yêu cầu theo đúng ý nghĩa tên `ofType`.

## 10. Không nên giải quyết bằng raw type hoặc cast unchecked

Nếu API trả `List<?>` mà người gọi tự viết:

```java
List<?> unknown = service.names();

// Không nên:
@SuppressWarnings("unchecked")
List<String> names = (List<String>) unknown;
```

Việc ép kiểu như vậy có thể không chứng minh được phần tử thực tế là `String`. Generic hoạt động chủ yếu qua **type erasure**; lúc chạy, việc cast sang `List<String>` không kiểm tra từng phần tử. Nếu danh sách thực sự chứa `Integer`, lần đọc đầu tiên được xử lý như `String` có thể ném `ClassCastException`.

Tương tự, raw `List` làm mất phần lớn kiểm tra kiểu và tạo cảnh báo unchecked. Lỗi nằm ở hợp đồng API nên cần xử lý tại nơi khai báo, hoặc kiểm tra dữ liệu một cách có chủ đích trước khi chuyển kiểu.

Nếu cần chuyển một danh sách chứa các số sang `List<Number>` mà chỉ có `List<? extends Number>`, cách tạo **bản sao có kiểu** sau đây an toàn hơn cast:

```java
List<? extends Number> source = List.of(1, 2, 3);
List<Number> numbers = new ArrayList<>(source);
```

Constructor copy đọc được mọi phần tử dưới kiểu `Number`; không hứa hẹn rằng danh sách nguồn ban đầu là `List<Number>`.

## 11. Wildcard trong kiểu trả về vẫn có trường hợp chính đáng

Lời khuyên “hạn chế wildcard ở return type” **không phải lệnh cấm tuyệt đối**. Có những API mà bản chất kết quả là “một kiểu con nào đó chưa biết”.

### 11.1. Trả về một lớp runtime thuộc họ kiểu con

```java
static Class<? extends Number> numericType(boolean integerMode) {
    return integerMode ? Integer.class : Double.class;
}

Class<? extends Number> type = numericType(true);
System.out.println(type.getSimpleName()); // Integer
```

Ở đây, `Class<? extends Number>` nói đúng điều API biết: kết quả là một đối tượng `Class` mô tả kiểu `Number` hoặc một lớp con, nhưng không cam kết chính xác lớp nào cho mọi lời gọi. Wildcard diễn đạt **một quan hệ subtype thực sự cần công khai**, thay vì che đi kiểu phần tử cố định.

### 11.2. Interface có nhiều implementation với kiểu phần tử khác nhau

```java
interface NumericFeed {
    List<? extends Number> values();
}

final class IntegerFeed implements NumericFeed {
    @Override
    public List<Integer> values() {
        return List.of(1, 2, 3);
    }
}

final class DoubleFeed implements NumericFeed {
    @Override
    public List<Double> values() {
        return List.of(1.5, 2.5);
    }
}
```

Interface `NumericFeed` cho phép các implementation trả về các danh sách có kiểu phần tử khác nhau nhưng đều đọc được dưới dạng `Number`. Người dùng giữ tham chiếu kiểu `NumericFeed` sẽ phải xử lý `List<? extends Number>`.

Nếu việc duy trì **chính xác kiểu phần tử** là quan trọng, cân nhắc chuyển quan hệ này lên chính interface:

```java
interface TypedFeed<T extends Number> {
    List<T> values();
}

final class IntFeed implements TypedFeed<Integer> {
    @Override
    public List<Integer> values() {
        return List.of(1, 2, 3);
    }
}

TypedFeed<Integer> feed = new IntFeed();
List<Integer> integers = feed.values();
```

Thiết kế `TypedFeed<T>` cho người sử dụng cụ thể biết `T`, còn `NumericFeed` cho phép thao tác với nhiều implementation mà không cần khai báo tham số kiểu ở interface. **Không có một lựa chọn đúng cho mọi tình huống**: chọn theo việc caller có cần bảo toàn kiểu phần tử hay chỉ cần đọc chung dưới `Number`.

### 11.3. Khi wildcard thật sự là một phần của mô hình dữ liệu

Một API phản ánh dữ liệu có kiểu phần tử chưa biết từ plugin hoặc registry có thể có lý do trả `List<?>`; một API trả lớp runtime có thể dùng `Class<? extends Base>`. Trong những trường hợp này, wildcard truyền tải giới hạn tri thức thực sự của hệ thống.

Điều kiện cần:

1. Không thể hứa một kiểu cụ thể mà vẫn mô tả trung thực dữ liệu.
2. Các thao tác được thiết kế cho caller thực sự phù hợp với giới hạn wildcard.
3. Javadoc giải thích kiểu có thể thay đổi và caller được phép làm gì với kết quả.

Khi mọi người gọi đều cần `List<String>`, việc trả `List<?>` chỉ vì implementation có thể đổi một ngày nào đó thường là dấu hiệu của hợp đồng quá yếu.

## 12. Những lỗi thường gặp khi công bố return type

| Chữ ký hoặc hành vi | Hệ quả ở phía gọi | Hướng cải thiện |
| --- | --- | --- |
| `List<?> names()` dù dữ liệu luôn là chuỗi | Chỉ đọc chắc chắn `Object`, không gán được `List<String>`. | `List<String> names()`. |
| `List<? extends Number> scores()` dù chính API cam kết `Integer` | Không thêm phần tử, không gán được `List<Integer>`. | `List<Integer> scores()`. |
| `List<? extends Number> scores()` khi caller cần `List<Number>` | Caller phải sao chép hoặc sửa chữ ký API nhận dữ liệu. | Nếu phù hợp, công bố `List<Number>` từ bản sao có kiểu. |
| `List<? super Integer> ids()` dù danh sách thực là `List<Integer>` | Caller đọc chỉ chắc chắn `Object`. | `List<Integer> ids()`. |
| `<T> List<T> values()` không có thông tin bảo đảm `T` | Dễ phát sinh cast unchecked và lỗi runtime. | Gắn `T` với tham số, type token hoặc factory được kiểm chứng. |
| Trả `List<Number>` chứa dữ liệu từ `List<Integer>` bằng cast | Không đúng quan hệ bất biến của generics. | Copy có kiểu bằng `new ArrayList<>(source)` hoặc `List.copyOf(source)`. |
| Dùng `List<? extends T>` để biểu diễn kết quả không thể chỉnh sửa | Wildcard hạn chế thêm nhưng không bảo đảm collection bất biến. | Tạo danh sách không thể chỉnh sửa và tài liệu hóa rõ. |
| Bỏ wildcard ở mọi chỗ, kể cả tham số chỉ đọc | Giảm khả năng chấp nhận `List<Subtype>`. | Giữ wildcard có chủ đích ở tham số nguồn/đích theo PECS. |

## 13. Ví dụ tổng hợp: sửa API mà người gọi đang gặp khó

Chương trình Java 10+ dưới đây minh họa cả kết quả trả wildcard và thiết kế trả kiểu rõ ràng, đồng thời giữ wildcard ở tham số khi cần chấp nhận nhiều loại số.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

public class ReturnWildcardDemo {
    static final class ScoreService {
        private final List<Integer> stored = List.of(8, 9, 10);

        // Phiên bản quá yếu nếu caller thực sự cần kiểu Integer.
        List<? extends Number> wildcardScores() {
            return stored;
        }

        // Hợp đồng chính xác với dữ liệu thực tế.
        List<Integer> integerScores() {
            return List.copyOf(stored);
        }

        // Công khai Number một cách có kiểm tra kiểu, bằng bản sao.
        List<Number> numericScores() {
            return List.copyOf(stored);
        }
    }

    // Wildcard ở đầu vào: chấp nhận List<Integer>, List<Double>, List<Number>.
    static double average(Collection<? extends Number> values) {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Danh sách rỗng");
        }
        double total = 0;
        for (Number value : values) {
            total += value.doubleValue();
        }
        return total / values.size();
    }

    // T liên kết đầu vào với kết quả, không yêu cầu caller cast.
    static <T> List<T> duplicate(T value) {
        return List.of(value, value);
    }

    public static void main(String[] args) {
        ScoreService service = new ScoreService();

        List<? extends Number> limited = service.wildcardScores();
        Number first = limited.get(0);
        // limited.add(11); // Lỗi biên dịch.

        List<Integer> precise = service.integerScores();
        Integer score = precise.get(0);

        List<Number> publicNumbers = service.numericScores();
        double mean = average(publicNumbers);

        // Người gọi có thể tự copy wildcard nếu API chưa thay đổi.
        List<Number> localCopy = new ArrayList<>(limited);
        localCopy.add(11.5);

        List<String> labels = duplicate("OK");

        System.out.println(first);         // 8
        System.out.println(score);         // 8
        System.out.println(mean);          // 9.0
        System.out.println(localCopy);     // [8, 9, 10, 11.5]
        System.out.println(labels);        // [OK, OK]
    }
}
```

Lưu thành `ReturnWildcardDemo.java` rồi chạy:

```bash
javac ReturnWildcardDemo.java
java ReturnWildcardDemo
```

Phân tích hợp đồng:

- `wildcardScores()` hứa phần tử là một kiểu con chưa biết của `Number`, dù nội bộ đang lưu `Integer`. Người gọi bị giới hạn không cần thiết nếu thực chất họ cần danh sách mã kiểu `Integer`.
- `integerScores()` trả `List<Integer>`, bảo toàn thông tin chính xác và công bố snapshot không thể chỉnh sửa.
- `numericScores()` trả `List<Number>`, phù hợp khi dịch vụ có chủ ý công khai thao tác số học chung; `List.copyOf` cung cấp snapshot không thể chỉnh sửa và kiểu đích rõ ràng.
- `average(...)` dùng `Collection<? extends Number>` ở **đầu vào** để xử lý mọi nguồn số học phù hợp.
- `duplicate(...)` dùng `<T>` để giữ liên hệ kiểu của đối số và kết quả.

Phương thức `List.copyOf` loại bỏ `null` theo hợp đồng (ném `NullPointerException` nếu nguồn có phần tử null). Trong hệ thống có thể chứa `null`, cần thiết kế cách xử lý dữ liệu trước khi copy thay vì giả định tất cả factory tạo collection đều có cùng chính sách null.

## 14. Quy trình lựa chọn chữ ký trước khi phát hành API

Khi chuẩn bị viết một phương thức trả về generic, lần lượt trả lời:

1. **API biết chắc kiểu phần tử không?** Nếu biết chính xác `String`, `Integer` hoặc một kiểu nghiệp vụ cụ thể, trả `List<String>`, `List<Integer>` hoặc `List<MyType>` tương ứng.
2. **Caller cần thao tác dưới kiểu cha?** Nếu hợp đồng cho phép mọi giá trị `Number`, cân nhắc `List<Number>` và bản sao có kiểu để thực hiện điều đó an toàn.
3. **Kiểu kết quả có được quyết định từ đầu vào không?** Nếu có, dùng phương thức generic `<T>` gắn kiểu vào tham số `T`, `Class<T>` hoặc một nguồn đã được kiểm chứng.
4. **Wildcard có mô tả sự không xác định thật sự không?** Nếu chỉ biết một subtype của `Base`, `Class<? extends Base>` hoặc `List<? extends Base>` có thể đúng. Hãy đánh giá tác động tới từng caller.
5. **Caller có cần thay đổi collection không?** Quy định và tài liệu hóa rõ khả năng chỉnh sửa; đừng dùng wildcard như một “cờ bất biến”.
6. **Nếu caller phải cast, copy hay viết helper ở nhiều nơi, có thể đơn giản hóa API không?** Ưu tiên sửa hợp đồng tại nơi phát sinh vấn đề.
7. **Đã thử gọi API trong mã thực tế chưa?** Hãy viết ví dụ với assignment, `get`, `add` và truyền kết quả sang một phương thức khác để thấy những ràng buộc compile time.

### Một kiểm tra bằng ví dụ rất nhỏ

```java
List<? extends Number> fromApi = service.wildcardScores();

Number n = fromApi.get(0);            // Hợp lệ.
// List<Number> a = fromApi;          // Không hợp lệ.
// fromApi.add(Integer.valueOf(1));  // Không hợp lệ.

List<Number> copy = new ArrayList<>(fromApi); // Hợp lệ.
copy.add(1);                                 // Hợp lệ.
```

Nếu API mong muốn người gọi thường xuyên thực hiện thao tác gán hoặc thêm như trên, hãy xem wildcard có thực sự cần trong kết quả hay không.

## 15. Câu hỏi tự luyện

**Câu 1.** Dịch vụ luôn trả tập tên người dùng dạng `String`. Nên chọn `List<?>` hay `List<String>`? Vì sao?

**Đáp án:** `List<String>`, vì kiểu phần tử là một phần đã biết của hợp đồng; `List<?>` buộc người gọi đọc dưới kiểu `Object` và mất khả năng phối hợp với các API nhận `List<String>`.

**Câu 2.** Vì sao `List<? extends Number>` cho phép đọc ra `Number` nhưng không cho phép thêm một `Integer` tùy ý?

**Đáp án:** Kiểu phần tử thực tế có thể là `Double` hoặc kiểu con khác của `Number`. Đọc như `Number` an toàn với mọi trường hợp, còn thêm `Integer` không bảo đảm đúng kiểu thực tế.

**Câu 3.** Một API công khai `List<? super Integer>`. Người gọi có được ghi `Integer` không? Có thể gán trực tiếp phần tử đọc ra cho `Integer` không?

**Đáp án:** Có thể thêm `Integer` về mặt kiểm tra kiểu, nhưng chỉ có thể đọc chắc chắn như `Object`. Khả năng thêm lúc chạy vẫn phụ thuộc collection có hỗ trợ chỉnh sửa hay không.

**Câu 4.** Dữ liệu nội bộ là `List<Integer>`, nhưng API muốn trả snapshot chỉ đọc `List<Number>`. Cách viết nào hợp lệ trong Java 10+?

```java
List<Number> snapshot = List.copyOf(integers);
```

**Giải thích:** `List.copyOf` nhận `Collection<? extends E>`, cho phép suy luận `E` là `Number` từ kiểu đích. Kết quả không thể chỉnh sửa và không chứa `null`.

**Câu 5.** Tại sao `static <T> List<T> loadAll()` có thể là dấu hiệu thiết kế nguy hiểm nếu dữ liệu bên trong luôn là `List<String>`?

**Đáp án:** Caller có thể yêu cầu `List<Integer>` dù dữ liệu chỉ có chuỗi. Nếu implementation dùng unchecked cast để đáp ứng chữ ký, lỗi có thể xuất hiện khi đọc dữ liệu ở runtime. Phải có quan hệ kiểu thực sự hoặc kiểm tra dữ liệu; không tự tạo `T` chỉ để tránh wildcard.

**Câu 6.** `Class<? extends Number> numberType()` có nhất thiết là thiết kế kém không?

**Đáp án:** Không. Khi dịch vụ chỉ biết nó đang trả một lớp con nào đó của `Number`, wildcard thể hiện hợp đồng chính xác; vấn đề chỉ xuất hiện khi wildcard che đi thông tin kiểu vốn đã biết và cần cho người gọi.

## Ghi nhớ

1. Wildcard trong kiểu trả về thường **đẩy sự không chắc chắn về kiểu sang phía người gọi**. Không đưa nó vào API chỉ để trông “linh hoạt”.
2. `List<?>` chỉ cho đọc chắc chắn `Object`; `List<? extends T>` cho đọc `T` nhưng không thêm phần tử khác `null` an toàn; `List<? super T>` cho thêm `T` nhưng khi đọc chỉ chắc chắn `Object`.
3. **Ưu tiên kiểu trả về cụ thể** `List<String>`, `List<Integer>`, `List<Number>` khi hợp đồng dữ liệu cho phép.
4. Dùng **`<T>` có quan hệ kiểu thực** khi kiểu kết quả phụ thuộc vào tham số hoặc được kiểm chứng bằng type token; tránh generic giả và cast unchecked.
5. Wildcard đặc biệt hữu ích ở **đầu vào** theo PECS. Khi muốn kết quả không thể chỉnh sửa, hãy dùng cấu trúc thích hợp như `List.copyOf` và mô tả rõ hợp đồng runtime.
6. Wildcard ở kiểu trả về vẫn hợp lý nếu nó biểu diễn một subtype thực sự chưa xác định, chẳng hạn `Class<? extends Number>` hoặc một interface có nhiều implementation công khai các subtype khác nhau.

### Tài liệu tham khảo

- [Oracle Java Tutorials — Guidelines for Wildcard Use](https://docs.oracle.com/javase/tutorial/java/generics/wildcardGuidelines.html)
- [Oracle Java Tutorials — Upper Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/upperBounded.html)
- [Oracle Java Tutorials — Lower Bounded Wildcards](https://docs.oracle.com/javase/tutorial/java/generics/lowerBounded.html)
- [Java Language Specification — Wildcards và Parameterized Types, mục 4.5](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Java SE API — List và List.copyOf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html)
- [Java SE API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html)
