# Rủi ro dùng đối tượng lớp bao làm khóa đồng bộ

## Bối cảnh và mục tiêu

Từ Java 5, **autoboxing** cho phép Java tự chuyển giá trị nguyên thủy thành đối tượng lớp bao, chẳng hạn `int` thành `Integer`; **unboxing** thực hiện chiều ngược lại. Cơ chế này rất hữu ích khi làm việc với generics và collections, nhưng có một hệ quả quan trọng trong lập trình đa luồng: đối tượng lớp bao **không phải lựa chọn an toàn để làm khóa đồng bộ**.

Sau bài này, bạn cần có khả năng:

- Giải thích vì sao `synchronized` phụ thuộc vào **định danh đối tượng** (object identity), không phụ thuộc vào giá trị số hay `equals()`.
- Nhận diện lỗi khi dùng `Integer`, `Long`, `Boolean`, `Character` và các lớp bao khác làm monitor.
- Phân tích hai rủi ro khác nhau: **vô tình dùng chung khóa do cache** và **mất bảo vệ do tham chiếu khóa thay đổi**.
- Thay cách khóa này bằng `private final Object`, `Lock`, API atomic hoặc thao tác đồng thời phù hợp với dữ liệu.

## 1. Monitor khóa một đối tượng cụ thể

Trong Java, lệnh `synchronized (expression)` đánh giá `expression` để lấy một **tham chiếu đối tượng**, rồi lấy monitor của chính đối tượng đó. Hai luồng chỉ chặn nhau khi cùng dùng **một đối tượng thực sự** làm monitor. Hai đối tượng có giá trị bằng nhau nhưng khác định danh không tạo ra cùng một khóa.

```java
Integer a = Integer.valueOf(42);
Integer b = Integer.valueOf(42);

System.out.println(a.equals(b)); // true: cùng giá trị
System.out.println(a == b);      // true: cùng tham chiếu do cache Integer
```

`Integer.valueOf(int)` bảo đảm cache các giá trị từ `-128` đến `127` (và có thể cache thêm giá trị khác). Vì vậy, hai lời gọi ở ví dụ trên trả về cùng một đối tượng. Với các giá trị ngoài phạm vi bảo đảm, không được giả định kết quả `==` là `true` hay `false`. Đây là chi tiết tối ưu hóa và quy ước boxing, **không phải một cơ chế quản lý khóa**.

Các lớp bao biểu diễn *giá trị*. Trong Java hiện đại, các lớp bao kiểu nguyên thủy được xác định là **value-based classes**: mã nguồn không nên dựa vào định danh của chúng để đồng bộ. Trình biên dịch từ JDK 16 có thể cảnh báo khi gặp `synchronized` trên biến có kiểu lớp bao, ví dụ cảnh báo thuộc nhóm `synchronization`.

## 2. Rủi ro thứ nhất: dùng chung monitor ngoài ý muốn

Xem mã xử lý hai tác vụ độc lập:

```java
void updateOrder(Integer orderId) {
    synchronized (orderId) { // Không an toàn
        // Cập nhật đơn hàng
    }
}

void updateProfile(Integer profileId) {
    synchronized (profileId) { // Không an toàn
        // Cập nhật hồ sơ
    }
}
```

Nếu hai tác vụ nhận ID `42` thông qua autoboxing hoặc `Integer.valueOf(42)`, chúng có thể đang khóa **chính cùng một đối tượng `Integer` được cache**, dù đơn hàng và hồ sơ chẳng liên quan gì đến nhau.

Hậu quả có thể là:

- **Tranh chấp khóa không cần thiết:** công việc độc lập bị buộc chạy nối tiếp, làm tăng độ trễ.
- **Phụ thuộc ẩn giữa các thành phần:** thư viện hoặc đoạn mã khác cũng khóa trên đối tượng được chia sẻ có thể chặn tác vụ của bạn.
- **Tăng nguy cơ deadlock khi lồng nhiều khóa:** sự dùng chung monitor ngoài dự kiến có thể tạo thêm quan hệ chờ giữa các luồng nếu ứng dụng lấy nhiều khóa theo thứ tự khác nhau.

Nguy cơ này còn rõ hơn với `Boolean.TRUE`, `Boolean.FALSE` và các lớp bao có thể tái sử dụng đối tượng. Đánh dấu biến `private final Integer lock = Integer.valueOf(42)` **không giải quyết được** vấn đề: `final` giữ nguyên tham chiếu của trường nhưng không biến đối tượng lớp bao thành monitor thuộc quyền sở hữu riêng.

Đồng thời, tuyệt đối không xây logic đồng bộ dựa trên nhận định “ID lớn sẽ không trùng tham chiếu”. Phạm vi cache có thể khác nhau theo cách cài đặt và cấu hình JVM.

## 3. Rủi ro thứ hai: khóa thay đổi sau phép tăng/giảm

Ví dụ sau thường xuất hiện khi lập trình viên nhầm đối tượng bao với một biến đếm có thể thay đổi tại chỗ:

```java
public final class UnsafeCounter {
    private Integer count = 0;

    public void increment() {
        synchronized (count) { // Sai: khóa dựa trên giá trị hiện tại
            count++;           // Unbox -> cộng 1 -> box -> gán tham chiếu mới
        }
    }

    public int get() {
        return count;          // Đọc không được đồng bộ
    }
}
```

`Integer` bất biến: `count++` không sửa giá trị bên trong đối tượng hiện tại. Về mặt ý nghĩa, Java thực hiện các bước tương đương `count = Integer.valueOf(count.intValue() + 1)`. Sau khi tăng, `count` trỏ tới đối tượng đại diện cho **một giá trị khác**.

Một lịch thực thi có thể như sau:

1. Luồng A đọc `count = 0`, lấy monitor của đối tượng `Integer(0)` và bắt đầu xử lý.
2. Luồng A tăng `count` thành `1`; trường `count` giờ có thể trỏ đến `Integer(1)` trong khi A **vẫn giữ monitor của `Integer(0)`**.
3. Luồng B đọc `count = 1`, lấy monitor của `Integer(1)` và đi vào vùng tưởng là được bảo vệ, dù A chưa thoát vùng đồng bộ.
4. Hai luồng có thể truy cập cùng trạng thái mà không có một khóa chung; cập nhật có thể bị mất hoặc kết quả đọc bị sai.

Việc đọc/ghi `count` còn có vấn đề về **khả năng nhìn thấy dữ liệu giữa các luồng** (visibility). Không có một monitor ổn định chung hoặc cơ chế đồng bộ tương đương thì không có bảo đảm *happens-before* cần thiết cho trạng thái chia sẻ.

Điểm mấu chốt: `synchronized` lấy monitor từ **đối tượng tại thời điểm vào khối**. Khi trường đang dùng làm biểu thức khóa được gán sang tham chiếu khác, monitor đang giữ không tự chuyển sang đối tượng mới.

## 4. Một số tình huống sai khác

| Cách viết | Vấn đề chính |
| --- | --- |
| `synchronized (Integer.valueOf(id))` | Phụ thuộc vào tái sử dụng đối tượng lớp bao; có thể chia sẻ monitor với mã không liên quan. |
| `synchronized (boxedCount)` rồi `boxedCount++` | Tham chiếu khóa thay đổi, các luồng có thể khóa những đối tượng khác nhau. |
| `private static final Boolean LOCK = Boolean.TRUE` | `final` không mang lại quyền sở hữu độc quyền; `Boolean.TRUE` có thể được dùng ở khắp ứng dụng. |
| `synchronized (nullableId)` | Nếu `nullableId == null`, lệnh đồng bộ ném `NullPointerException`; các lớp bao có thể chứa `null`. |
| `synchronized (Long.valueOf(key))` | Lớp bao `Long` cũng là đối tượng biểu diễn giá trị; danh tính đối tượng không phải hợp đồng khóa. |

Các lỗi này có thể khó tái hiện bằng bài thử tuần tự. Một chương trình chạy “ổn” với ít luồng hoặc một vài giá trị ID không chứng minh được cách đồng bộ là đúng.

## 5. Giải pháp: khóa riêng, ổn định và có quyền sở hữu rõ ràng

Nếu cần bảo vệ **nhiều thao tác** trên trạng thái chung bằng `synchronized`, dùng đối tượng khóa được tạo riêng và giữ nguyên trong suốt vòng đời của chủ sở hữu:

```java
public final class SafeCounter {
    private final Object lock = new Object();
    private int count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public int get() {
        synchronized (lock) {
            return count;
        }
    }
}
```

Thiết kế này có ba đặc điểm quan trọng:

1. `new Object()` tạo một monitor độc lập, thuộc quyền sở hữu của `SafeCounter`; trường `private` không để mã khác tùy tiện sử dụng khóa.
2. `final` bảo đảm trường `lock` không bị đổi sang một đối tượng khác sau khi khởi tạo.
3. Cả thao tác ghi **và đọc** `count` dùng cùng monitor, tạo quan hệ *happens-before* phù hợp để đảm bảo tính nguyên tử của vùng tới hạn và khả năng nhìn thấy cập nhật.

Không sử dụng `Integer`, `Long`, `Boolean` hay các đối tượng giá trị tương tự để thay cho `new Object()` trong mẫu này.

### Khi chỉ cần bộ đếm: dùng `AtomicInteger`

Nếu yêu cầu là tăng, giảm hoặc đọc một giá trị nguyên độc lập, `AtomicInteger` (có từ Java 5, vẫn dùng tốt trong Java hiện đại) thường ngắn gọn hơn:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int incrementAndGet() {
        return count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
```

Các thao tác như `incrementAndGet()` cập nhật nguyên tử và có bảo đảm bộ nhớ phù hợp. Tuy nhiên, hai thao tác atomic riêng lẻ **không tự biến một chuỗi nhiều bước thành một giao dịch nguyên tử**; khi cần duy trì bất biến giữa nhiều trường dữ liệu, vẫn phải thiết kế cơ chế đồng bộ cho toàn bộ thao tác.

### Khi cập nhật theo từng khóa nghiệp vụ

Nếu mục tiêu chỉ là cập nhật giá trị trong bản đồ theo ID, cân nhắc thao tác nguyên tử được cung cấp bởi `ConcurrentHashMap`, thay vì `synchronized` trên ID đã boxing:

```java
import java.util.concurrent.ConcurrentHashMap;

public final class Inventory {
    private final ConcurrentHashMap<Long, Integer> quantities =
            new ConcurrentHashMap<>();

    public void add(long productId, int delta) {
        quantities.merge(productId, delta, Integer::sum);
    }

    public int get(long productId) {
        return quantities.getOrDefault(productId, 0);
    }
}
```

Ở đây, `Long` và `Integer` chỉ đóng vai trò **khóa và giá trị dữ liệu** của map; chúng không được dùng làm monitor. `merge` cung cấp thao tác cập nhật nguyên tử tại mục nhập tương ứng, phù hợp với yêu cầu chỉ thay đổi một giá trị. Với các ràng buộc liên quan nhiều mục nhập hoặc nhiều cấu trúc dữ liệu, cần cơ chế điều phối rộng hơn như khóa riêng hoặc `Lock`.

Nếu buộc phải có một monitor riêng cho **mỗi ID**, một bảng ánh xạ `ID -> Object` có thể được xây dựng theo cách an toàn cho luồng. Nhưng phải quản lý vòng đời khóa cẩn thận: **xóa khóa khỏi bảng trong khi vẫn có luồng giữ hoặc đang chờ khóa có thể tạo ra hai monitor khác nhau cho cùng ID**. Vì vậy, chỉ chọn hướng này khi đã thiết kế rõ việc cấp phát, giữ tham chiếu và thu hồi khóa; không lấy trực tiếp đối tượng lớp bao của ID làm monitor.

## 6. Cách rà soát mã nguồn và sửa lỗi

Khi gặp `synchronized (someExpression)` hoặc lời gọi `wait()`/`notify()` trên một lớp bao, hãy xác định:

1. **Kiểu thực sự của đối tượng là gì?** Nếu là `Integer`, `Long`, `Short`, `Byte`, `Boolean`, `Character`, `Float`, `Double`, cần xem đây là dấu hiệu thiết kế sai monitor.
2. **Ai tạo và sở hữu đối tượng khóa?** Một wrapper có thể được cache hoặc xuất hiện ở nhiều phần của ứng dụng; một khóa riêng nên thuộc về đúng thành phần quản lý trạng thái.
3. **Tham chiếu có thể thay đổi không?** Kiểm tra `++`, `--`, `+=`, phép gán, tự boxing hoặc các phép biến đổi khác khiến biểu thức khóa trỏ sang đối tượng mới.
4. **Tất cả đường đọc/ghi có dùng cùng cơ chế không?** Đồng bộ chỉ ở một phương thức không bảo vệ được những phương thức còn lại nếu chúng truy cập cùng dữ liệu mà không phối hợp.
5. **Có API đồng thời chuyên dụng đơn giản hơn không?** Ưu tiên `AtomicInteger`/`AtomicLong` cho một biến độc lập, `ConcurrentHashMap` cho thao tác map theo key, hoặc khóa riêng cho vùng tới hạn gồm nhiều bước.

Trong code review, một thay đổi từ `synchronized (boxedCounter)` sang `synchronized (new Object())` **ngay bên trong phương thức** cũng là lỗi: mỗi lời gọi lại tạo khóa mới. Đối tượng khóa phải được lưu trong trường dùng chung đúng phạm vi cần bảo vệ, thường là `private final Object lock`.

## 7. Tình huống tự kiểm tra

**Tình huống A.** Hai service hoàn toàn độc lập cùng chạy `synchronized (Integer.valueOf(10))`. Chúng có thể chặn nhau không? **Có.** `Integer.valueOf(10)` dùng một đối tượng cache chung, nên hai vùng đồng bộ chia sẻ monitor.

**Tình huống B.** Đổi thành `private final Integer lock = Integer.valueOf(10)` có an toàn không? **Không.** Trường giữ nguyên tham chiếu nhưng đối tượng vẫn có thể bị mã khác sử dụng làm monitor. Thay bằng `private final Object lock = new Object()`.

**Tình huống C.** Bộ đếm `Integer` được tăng trong `synchronized (count)` có luôn an toàn khi chỉ có một luồng ghi? **Không thể kết luận.** Các luồng đọc hoặc ghi khác vẫn cần cơ chế đồng bộ nhất quán; tham chiếu khóa sẽ đổi khi giá trị đổi. Nếu thật sự chỉ có một luồng truy cập toàn bộ trạng thái, không có nhu cầu dùng monitor cho bộ đếm ấy.

**Tình huống D.** Cần tăng một bộ đếm được gọi đồng thời từ nhiều luồng, không có bất biến liên quan trường khác. Cách phù hợp là gì? **`AtomicInteger.incrementAndGet()`** là lựa chọn trực tiếp, ngắn gọn.

## Ghi nhớ

Autoboxing/unboxing là tính năng thiết thực được giới thiệu từ Java 5, nhưng **lớp bao phục vụ biểu diễn giá trị, không phục vụ định danh khóa**. Không đồng bộ trên các đối tượng lớp bao, kể cả khi biến là `final` hoặc mã chạy có vẻ đúng ở một phạm vi giá trị nhất định. Hãy dùng đối tượng monitor riêng, ổn định và đồng nhất giữa mọi đường truy cập, hoặc chọn API đồng thời chuyên dụng theo bài toán.

### Tài liệu tham khảo

- [Java Language Specification — Boxing Conversion, §5.1.7](https://docs.oracle.com/javase/specs/jls/se20/html/jls-5.html#jls-5.1.7): quy định boxing và giới hạn các bảo đảm về định danh.
- [Java SE 25 — `Integer.valueOf(int)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): bảo đảm cache từ `-128` đến `127`, có thể cache thêm giá trị khác.
- [OpenJDK JEP 390 — Warnings for Value-Based Classes](https://openjdk.org/jeps/390): lý do tránh đồng bộ trên lớp bao và cảnh báo của trình biên dịch.
