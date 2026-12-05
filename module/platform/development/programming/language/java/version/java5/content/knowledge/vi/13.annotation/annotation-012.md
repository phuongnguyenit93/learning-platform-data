# @Deprecated và thông báo vòng đời API

## 1. Vì sao một API vẫn tồn tại nhưng không nên tiếp tục sử dụng?

Phần mềm được bảo trì trong nhiều năm: phương thức có thể được đổi tên cho rõ nghĩa, cấu trúc dữ liệu có thể được thay bằng hợp đồng an toàn hơn, hoặc một cách triển khai cũ có thể không còn đáp ứng yêu cầu. Nếu xóa API ngay, mã của những ứng dụng đang phụ thuộc vào nó có thể không biên dịch hoặc không hoạt động sau khi nâng cấp. Nếu giữ API mà không thông báo, người phát triển tiếp tục viết mã mới dựa trên hợp đồng sắp thay đổi.

**`@Deprecated`** giải quyết một phần vấn đề đó bằng cách gắn **siêu dữ liệu vòng đời** vào một phần tử API. Khi một phần tử được đánh dấu deprecated, tác giả API thông báo rằng **người dùng được khuyến khích chuyển sang lựa chọn khác**; trình biên dịch và công cụ phát triển có thể hiển thị cảnh báo. Phần tử vẫn có thể được gọi khi còn hiện diện trong phiên bản thư viện hiện tại.

Cơ chế `@Deprecated` có từ Java 5 và vẫn rất thiết thực trong Java hiện đại. Từ Java 9, hai thuộc tính `since` và `forRemoval` giúp thông báo rõ hơn **thời điểm bắt đầu deprecated** và **ý định loại bỏ trong tương lai**. Bài học tập trung vào quy trình quản lý API hiện hành, không dựa vào cách gọi các API lỗi thời để minh họa.

Sau bài này, bạn có thể:

- Giải thích chính xác tác dụng và giới hạn của `@Deprecated`.
- Dùng `since`, `forRemoval` và thẻ Javadoc `@deprecated` để công bố vòng đời API.
- Phân biệt cảnh báo `deprecation` với cảnh báo `removal`.
- Thiết kế phương án chuyển đổi để người dùng API nâng cấp theo từng bước.
- Nhận biết tác động đến tính tương thích mã nguồn, tương thích nhị phân và cách xử lý cảnh báo có kiểm soát.

## 2. `@Deprecated` thực sự làm gì?

Annotation chuẩn `java.lang.Deprecated` báo cho trình biên dịch và công cụ rằng một phần tử chương trình **không nên được sử dụng trong mã mới**, vì có phương án tốt hơn, có rủi ro, hoặc không còn được khuyến nghị.

Ví dụ ngắn:

```java
class DeliveryPricing {
    @Deprecated
    static long fee(long subtotalVnd) {
        return calculateShippingFee(subtotalVnd);
    }

    static long calculateShippingFee(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }
        return subtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Việc gắn `@Deprecated` lên `fee` không tự làm các việc sau:

- Không xóa phương thức khỏi class.
- Không ngăn JVM gọi phương thức đang tồn tại.
- Không tự chuyển lời gọi sang `calculateShippingFee`.
- Không tự bảo đảm rằng hành vi của API cũ và API mới tương đương.
- Không tự đặt ngày xóa hay làm mất tính tương thích nhị phân ngay lập tức.

Tác dụng chính là **phát tín hiệu cho người dùng và công cụ**. Lời gọi đến `fee` từ mã được biên dịch bên ngoài nơi khai báo có thể phát sinh cảnh báo. Trong khi đó, việc tính phí vẫn do thân phương thức thực hiện.

`@Deprecated` có thể được áp dụng cho các khai báo API như lớp, interface, enum, phương thức, constructor và trường; Java hiện đại cũng có cơ chế deprecated module. Dấu hiệu này mang ý nghĩa đặc biệt với các phần tử công khai vì nó ảnh hưởng trực tiếp đến người dùng thư viện.

> Một API “đã cũ” chưa chắc đã được đánh dấu deprecated. Tình trạng deprecated phải được xác định từ hợp đồng và tài liệu của phiên bản API thực tế đang sử dụng, thay vì dự đoán dựa trên tuổi của một phương thức.

## 3. Hai mức vòng đời: deprecated thông thường và dự kiến loại bỏ

Từ Java 9, kiểu annotation `Deprecated` có hai phần tử tùy chọn:

```java
@Deprecated(since = "2.2", forRemoval = false)
```

| Thuộc tính | Kiểu, mặc định | Ý nghĩa |
| --- | --- | --- |
| `since` | `String`, mặc định chuỗi rỗng `""` | Phiên bản **bắt đầu được đánh dấu deprecated** |
| `forRemoval` | `boolean`, mặc định `false` | `true` nếu tác giả **dự định loại bỏ** phần tử trong phiên bản tương lai |

### 3.1. `forRemoval = false`

```java
@Deprecated(since = "2.2", forRemoval = false)
public static long fee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

Đây là **ordinary deprecation**: không khuyến khích dùng trong mã mới, nhưng tại thời điểm đánh dấu **không có ý định cụ thể loại bỏ** API. Người dùng vẫn nên lập kế hoạch chuyển đổi khi có lựa chọn thay thế thích hợp. Giá trị mặc định của `forRemoval` là `false`.

### 3.2. `forRemoval = true`

```java
@Deprecated(since = "4.0", forRemoval = true)
public static long oldFee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

Đây là **terminal deprecation**: tác giả có ý định loại bỏ API trong một phiên bản tương lai. Các lời gọi cần được ưu tiên chuyển đổi vì nếu API thật sự bị xóa sau này, người dùng có nguy cơ gặp lỗi khi biên dịch hoặc chạy phiên bản mới.

**`forRemoval = true` không xác định ngày xóa.** Cờ này chỉ báo **ý định**, không bảo đảm một thời điểm, số phiên bản còn hỗ trợ hay chính sách nâng cấp. Các thông tin đó phải đến từ thông báo phát hành và chính sách phiên bản của thư viện.

### 3.3. Ý nghĩa của `since`

`since = "2.2"` mô tả **phiên bản mà API lần đầu được đánh dấu deprecated**, không phải phiên bản đầu tiên API được giới thiệu. Với thư viện tự phát triển, chuỗi `"2.2"` thường là phiên bản **của thư viện**; đối với API JDK, nó thường là phiên bản JDK.

Đừng nhầm hai thông tin:

| Cách ghi | Trả lời câu hỏi |
| --- | --- |
| `@Deprecated(since = "2.2")` | “API bắt đầu bị khuyến cáo ngừng dùng từ khi nào?” |
| Thẻ Javadoc `@since 1.0` | “API xuất hiện lần đầu từ phiên bản nào?” |
| `@Deprecated(forRemoval = true)` | “Tác giả có dự định loại bỏ API trong tương lai không?” |

`since` là metadata mang tính thông tin; Java không tự dùng chuỗi này để từ chối lời gọi ở một phiên bản cụ thể.

## 4. Kết hợp `@Deprecated` với thẻ Javadoc `@deprecated`

Trong Java có **hai cơ chế khác nhau**, cần dùng cùng nhau khi công bố một API deprecated:

1. **`@Deprecated`** viết phía trước khai báo Java: tín hiệu có cấu trúc cho compiler và công cụ.
2. **`@deprecated`** viết **bên trong comment Javadoc**: giải thích lý do và cách chuyển đổi để lập trình viên thực hiện.

Đặc biệt lưu ý chữ hoa/chữ thường: `@Deprecated` là annotation; `@deprecated` là thẻ tài liệu.

```java
/**
 * Tính phí vận chuyển bằng tên phương thức cũ.
 *
 * @param subtotalVnd giá trị đơn hàng tính bằng đồng, không âm
 * @return phí vận chuyển tính bằng đồng
 * @deprecated Từ phiên bản 2.2, sử dụng
 *             {@link #calculateShippingFee(long)}.
 *             Phương thức thay thế dùng cùng đơn vị và quy tắc tính phí.
 */
@Deprecated(since = "2.2", forRemoval = false)
public static long fee(long subtotalVnd) {
    return calculateShippingFee(subtotalVnd);
}
```

Thông báo có ích nên cho người đọc biết:

- **Vì sao** API không còn được khuyến nghị (ví dụ tên không rõ nghĩa hoặc hợp đồng không còn phù hợp).
- **Từ phiên bản nào** thay đổi có hiệu lực.
- **Thay bằng API nào**, tốt nhất kèm `{@link ...}` để công cụ tài liệu tạo liên kết.
- **Khác biệt về hành vi** khi chuyển đổi: kiểu trả về, đơn vị, xử lý `null`, exception, độ chính xác, side effect và hiệu năng nếu liên quan.
- **Mức độ khẩn cấp**: ordinary deprecation hay for removal, cùng mốc di chuyển nếu dự án đã công bố.

Theo khuyến nghị API của Java, nếu đã có thẻ `@deprecated` thì nên có annotation `@Deprecated` tương ứng và ngược lại. Việc chỉ thêm annotation khiến compiler cảnh báo nhưng không cho người gọi biết cách sửa. Việc chỉ viết Javadoc có thể khiến cơ chế cảnh báo không nhất quán.

## 5. Ví dụ hoàn chỉnh: API cũ và API mới cùng hoạt động

Giả sử phiên bản 2.2 của một thư viện đổi tên hàm `fee` thành `calculateShippingFee` để làm rõ đơn vị và mục đích. Trong giai đoạn chuyển đổi, hàm cũ có thể **ủy quyền** sang hàm mới để tránh nhân đôi logic.

Tạo tệp `DeprecationDemo.java`:

```java
import java.lang.reflect.Method;

public class DeprecationDemo {
    public static void main(String[] args) throws NoSuchMethodException {
        long charge = ShippingFees.calculateShippingFee(100_000L);
        System.out.println(charge); // 30000

        // Nếu bỏ chú thích: lời gọi hàm cũ có thể phát cảnh báo deprecation.
        // long oldCharge = ShippingFees.fee(100_000L);

        Method oldMethod = ShippingFees.class
                .getDeclaredMethod("fee", long.class);
        Deprecated lifecycle = oldMethod.getAnnotation(Deprecated.class);

        System.out.println(lifecycle != null);        // true
        System.out.println(lifecycle.since());         // 2.2
        System.out.println(lifecycle.forRemoval());    // false
    }
}

final class ShippingFees {
    private ShippingFees() {
    }

    /**
     * Tên cũ của API tính phí.
     *
     * @deprecated Từ phiên bản 2.2, thay bằng
     *             {@link #calculateShippingFee(long)}.
     *             Hai phương thức có cùng quy tắc và đơn vị đồng.
     */
    @Deprecated(since = "2.2", forRemoval = false)
    public static long fee(long subtotalVnd) {
        return calculateShippingFee(subtotalVnd);
    }

    /** Tính phí vận chuyển theo tổng tiền đơn hàng, đơn vị VND. */
    public static long calculateShippingFee(long subtotalVnd) {
        if (subtotalVnd < 0L) {
            throw new IllegalArgumentException(
                    "subtotalVnd must be non-negative");
        }
        return subtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

Ví dụ có hai điểm cần hiểu:

**Một là**, cả hai phương thức vẫn tồn tại. Lời gọi cũ có thể chạy được ở phiên bản này, trong khi code mới gọi `calculateShippingFee`. Gắn deprecation không thay đổi bytecode lời gọi thành lời gọi mới.

**Hai là**, `@Deprecated` có retention `RUNTIME`. Có thể đọc bằng reflection như `getAnnotation(Deprecated.class)` để làm báo cáo API hoặc kiểm tra metadata. Tuy nhiên, việc đọc annotation **không phải điều kiện** để compiler tạo cảnh báo; đó là hai cách tiêu thụ metadata độc lập.

Với mã thực tế, cần xác định hai phương thức thực sự có thể tương đương hay không. Nếu API mới nhận thêm tham số, trả về kiểu khác hoặc xử lý lỗi khác, **không thể** đơn giản delegate mà không tính đến hợp đồng cũ. Hãy mô tả rõ cách chuyển đổi trong Javadoc.

## 6. Cảnh báo khi biên dịch: `deprecation` và `removal`

Trình biên dịch Java phân biệt hai nhóm cảnh báo tương ứng với trạng thái:

| Loại | Điều kiện thường gặp | Ý nghĩa đối với người gọi |
| --- | --- | --- |
| `deprecation` | Sử dụng API có `forRemoval = false` | Nên tìm lựa chọn thay thế và lập kế hoạch chuyển đổi |
| `removal` | Sử dụng API có `forRemoval = true` | Cần ưu tiên chuyển đổi vì API được dự định loại bỏ |

Cảnh báo có thể xuất hiện khi sử dụng một phần tử deprecated qua việc gọi, truy cập hoặc ghi đè trong mã được biên dịch. Java Language Specification quy định một số trường hợp ngoại lệ để tránh phát cảnh báo lặp hoặc không có ích (chẳng hạn cùng lớp ngoài cùng, một số khai báo import và phạm vi đã được cho phép suppression). Vì vậy, **không thấy cảnh báo ở một vị trí cụ thể không chứng minh API chưa bị deprecated**.

Với `javac`, khi muốn kiểm tra kỹ:

```text
javac -Xlint:deprecation DeprecationDemo.java
javac -Xlint:removal DeprecationDemo.java
```

Các lệnh trên chỉ minh họa tùy chọn biên dịch; chương trình trong ví dụ sẽ không có lời gọi deprecated trực tiếp vì dòng đó đang được chú thích. Khi bật lại lời gọi đến `fee` từ `DeprecationDemo`, có thể quan sát nhóm cảnh báo tương ứng.

Nếu dự án thiết lập cảnh báo thành lỗi trong CI, việc thêm `@Deprecated` có thể khiến quy trình build cần được cập nhật, dù phần tử cũ **vẫn còn hoạt động**. Nhóm thư viện nên công bố thay đổi này trong release notes và cung cấp đường chuyển đổi.

### 6.1. Bỏ cảnh báo có phạm vi hẹp khi thật sự cần

Trong quá trình chuyển đổi, đôi lúc cần duy trì một adapter đang gọi API cũ. Khi đã có lý do rõ ràng, có thể tạm thời suppression tại phạm vi nhỏ:

```java
final class TemporaryShippingAdapter {
    private TemporaryShippingAdapter() {
    }

    // Chỉ giữ tại ranh giới tương thích với khách hàng cũ.
    @SuppressWarnings("deprecation")
    static long feeForOlderClient(long subtotalVnd) {
        return ShippingFees.fee(subtotalVnd);
    }
}
```

`@SuppressWarnings("deprecation")` dùng cho cảnh báo ordinary deprecation, còn `@SuppressWarnings("removal")` dành cho terminal deprecation. Đây là **hai nhóm cảnh báo khác nhau**; không nên cho rằng chuỗi `"deprecation"` tự bao phủ `"removal"`.

Suppression không làm phương thức cũ an toàn hơn và không ngăn lỗi tương thích khi API bị xóa về sau. Nên gắn việc suppression với một kế hoạch chuyển đổi, một vị trí sở hữu rõ ràng và phạm vi nhỏ nhất có thể kiểm soát.

### 6.2. API deprecated được dùng từ API deprecated khác

Theo quy tắc cảnh báo của Java, sử dụng API ordinary deprecated trong một khai báo cũng deprecated có thể không phát deprecation warning thông thường. Nhưng nếu phần tử bị dùng có `forRemoval = true`, cảnh báo removal vẫn có thể xuất hiện ngay cả khi mã đang gọi cũng mang `@Deprecated`. Cơ chế này nhấn mạnh nguy cơ API dự kiến sẽ không còn tồn tại.

## 7. Thông báo vòng đời API cho người dùng như thế nào?

Trong thư viện và nền tảng có nhiều ứng dụng phụ thuộc, annotation là **điểm khởi đầu** của một thông điệp vòng đời, không phải toàn bộ quy trình thông báo. Một lộ trình có thể gồm các giai đoạn:

```mermaid
flowchart LR
    A[API đang hỗ trợ] --> B[Công bố API thay thế]
    B --> C[Deprecated thông thường]
    C --> D{Có kế hoạch loại bỏ?}
    D -- Chưa --> E[Duy trì và hướng dẫn di chuyển]
    D -- Có --> F[forRemoval = true]
    F --> G[Thông báo phiên bản và thời hạn]
    G --> H[Loại bỏ theo chính sách phát hành]
```

Sơ đồ là **quy trình đề xuất**, không phải chuyển trạng thái tự động của Java. Một thư viện có thể giữ API ordinary deprecated rất lâu; một API terminally deprecated chỉ bị xóa khi nhóm bảo trì thực sự thay đổi thư viện.

Đối với API công khai, thông báo nên xuất hiện ở nhiều nơi phù hợp:

| Kênh | Nội dung cần truyền đạt |
| --- | --- |
| `@Deprecated(since, forRemoval)` | Trạng thái máy có thể đọc và cảnh báo compiler |
| Javadoc `@deprecated` | Lý do, liên kết đến API thay thế, khác biệt hành vi |
| Changelog/release notes | Phiên bản bắt đầu deprecated, mức ưu tiên chuyển đổi |
| Hướng dẫn migration | Mã trước/sau, thay đổi kiểu, exception, cấu hình hoặc đơn vị |
| Chính sách phiên bản | Điều kiện loại bỏ, thời gian hỗ trợ và mức độ tương thích |
| Theo dõi sử dụng | Xác định vị trí còn phụ thuộc, theo cách đo đếm và bảo vệ dữ liệu phù hợp |

Một thông báo tốt cần nêu **hành động cụ thể** cho người dùng API, thay vì chỉ nói chung chung “không nên dùng nữa”.

## 8. Quy trình chuyển đổi thực tế cho một API

Giả sử hệ thống sử dụng `ShippingFees.fee(orderTotal)`. Để chuyển sang `calculateShippingFee(orderTotal)` mà giảm rủi ro:

1. **Xác định hợp đồng cũ.** Ghi lại đơn vị tiền, điều kiện đầu vào, giá trị trả về, trường hợp đặc biệt và exception.
2. **Giới thiệu API thay thế.** Viết tài liệu, bổ sung ví dụ và kiểm tra hành vi mới. Nếu cần tương thích, giữ phương thức cũ delegate sang phương thức mới khi tương đương.
3. **Đánh dấu `@Deprecated`.** Điền đúng `since` và `forRemoval` theo chính sách, viết Javadoc `@deprecated` hướng dẫn.
4. **Tìm nơi sử dụng.** Dùng IDE, tìm kiếm mã nguồn, cảnh báo compiler hoặc báo cáo phụ thuộc để lập danh sách.
5. **Chuyển từng nơi gọi.** So sánh kết quả nghiệp vụ trước/sau, đặc biệt với lỗi, null, đơn vị và giới hạn dữ liệu.
6. **Theo dõi mức độ hoàn tất.** Loại bỏ các suppression tạm sau khi mã gọi đã được chuyển đổi.
7. **Chỉ xem xét loại bỏ sau khi công bố chính sách.** Khi đã dự kiến xóa, có thể dùng `forRemoval=true` trong một bản phát hành phù hợp và chuẩn bị thay đổi không tương thích ở bản sau.

Trước và sau của mã gọi:

```java
// Trước: tên API cũ, cần chuyển đổi.
// long shippingFee = ShippingFees.fee(100_000L);

// Sau: tên API mô tả rõ cách tính.
long shippingFee = ShippingFees.calculateShippingFee(100_000L);
```

Trong ví dụ này chỉ đổi tên vì hai phương thức cùng hành vi. Nếu API mới dùng đối tượng `Money` thay cho `long`, quá trình chuyển đổi còn cần xác nhận cách đổi đơn vị, làm tròn và tính đúng giá trị.

## 9. Tương thích mã nguồn và tương thích nhị phân

**Đánh dấu deprecated** và **loại bỏ API** là hai thay đổi rất khác nhau.

| Thay đổi | Tác động thường gặp |
| --- | --- |
| Thêm `@Deprecated` vào phương thức còn tồn tại | Lời gọi vẫn có thể biên dịch; có thể xuất hiện cảnh báo mới |
| Thay `forRemoval=false` thành `true` | Cảnh báo trở nên cấp bách hơn; API vẫn tồn tại khi chưa xóa |
| Sửa chữ ký hoặc xóa phương thức | Mã nguồn cũ có thể không biên dịch; mã đã biên dịch có thể lỗi liên kết/runtime |
| Giữ wrapper tương thích gọi sang API mới | Hỗ trợ di chuyển dần, nếu hợp đồng và hành vi phù hợp |

Ví dụ, một chương trình đã biên dịch tham chiếu đến phương thức `fee(long)`. Nếu một phiên bản thư viện về sau **xóa phương thức** mà chương trình không được cập nhật/biên dịch lại, JVM có thể ném `NoSuchMethodError` khi cố liên kết lời gọi đó. Đây là một rủi ro **tương thích nhị phân**; không phải lỗi do annotation trực tiếp gây ra.

Tương tự, nếu API thay thế đổi nghĩa của tham số hoặc có xử lý ngoại lệ khác, việc thay mã gọi có thể **biên dịch thành công nhưng cho kết quả nghiệp vụ khác**. Vì vậy cần kiểm thử hợp đồng và hướng dẫn migration, không chỉ sửa các cảnh báo trong IDE.

## 10. Dùng reflection đọc tình trạng deprecated

`@Deprecated` có retention `RUNTIME`, nên một công cụ có thể đọc metadata của phần tử cụ thể:

```java
import java.lang.reflect.Method;

Method method = ShippingFees.class.getDeclaredMethod("fee", long.class);
Deprecated annotation = method.getAnnotation(Deprecated.class);

if (annotation != null) {
    System.out.println("Deprecated since: " + annotation.since());
    System.out.println("For removal: " + annotation.forRemoval());
}
```

Việc này phù hợp cho công cụ báo cáo API hoặc kiểm tra sự hiện diện của metadata trên phần tử được khai báo. Tuy nhiên, cách phát hiện không đồng nghĩa với việc có thể tự suy ra **thời điểm xóa thực tế**. Chỉ có nguồn thông báo của tác giả thư viện mới xác nhận chính sách.

Khi cần xem metadata của một phương thức, hãy tìm **đúng chữ ký và đúng kiểu khai báo**. Annotation trên một phương thức lớp cha không có nghĩa metadata đó đương nhiên xuất hiện trực tiếp trên phương thức ghi đè ở lớp con.

Trong hệ thống thực tế, không cần quét reflection khi chỉ muốn tránh dùng API deprecated: trình biên dịch, IDE và tài liệu API thường đã cung cấp các tín hiệu hữu ích hơn.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ `@Deprecated` khiến phương thức ngừng chạy | Hiểu sai rủi ro và hành vi runtime | Xác nhận API có còn trong phiên bản đang dùng không |
| Chỉ thêm annotation, không có Javadoc hướng dẫn | Người dùng thấy cảnh báo nhưng không biết thay bằng gì | Viết `@deprecated`, lý do và liên kết đến lựa chọn thay thế |
| Dùng `since` làm phiên bản giới thiệu API | Metadata sai ý nghĩa | `since` trong annotation là lúc **bắt đầu deprecated** |
| Cho rằng `forRemoval=true` đồng nghĩa xóa ở bản kế tiếp | Dự báo sai lịch trình nâng cấp | Đọc kế hoạch và chính sách phát hành thực tế |
| Che mọi cảnh báo bằng `@SuppressWarnings` trên cả package/lớp | Mất tín hiệu khi xuất hiện phụ thuộc mới | Giới hạn suppression ở adapter hoặc đoạn chuyển đổi cần thiết |
| Chuyển API chỉ bằng đổi tên | Bỏ sót thay đổi về kiểu, đơn vị và hành vi | So sánh hợp đồng, kiểm thử trước/sau |
| Xóa API cũ ngay trong bản vá nhỏ | Nguy cơ phá vỡ mã nguồn và mã đã biên dịch | Áp dụng chính sách tương thích và thông báo thay đổi |
| Nghĩ warning ordinary và removal là một | Xử lý sai mức ưu tiên | Phân biệt `"deprecation"` và `"removal"` |

Khi thấy cảnh báo liên quan deprecated trong dự án, nên ưu tiên **đọc tài liệu API** và xác định cách chuyển đổi. Nếu chưa có giải pháp thay thế, ghi nhận phụ thuộc để theo dõi và làm rõ chính sách từ chủ sở hữu thư viện.

## 12. Bài tập tự kiểm tra

### Bài 1: Dự đoán ý nghĩa

```java
@Deprecated(since = "3.1", forRemoval = false)
public static String formatLegacy(String text) {
    return text.trim();
}
```

**Câu hỏi:** Có thể khẳng định hàm sẽ bị xóa ở phiên bản 3.2 không? `since` nghĩa là gì?

**Đáp án:** Không. `since = "3.1"` chỉ phiên bản bắt đầu deprecated. `forRemoval=false` nói rằng tại thời điểm đánh dấu chưa có ý định cụ thể xóa hàm; không cung cấp lịch trình loại bỏ.

### Bài 2: Hai kiểu cảnh báo

```java
@Deprecated(since = "4.0", forRemoval = true)
public static int oldLimit() {
    return 10;
}
```

**Câu hỏi:** Cảnh báo loại nào cần xem xét khi mã khác gọi `oldLimit()`? Suppression nào đúng nhóm?

**Đáp án:** Đây là **terminal deprecation**, liên quan nhóm `removal`. Nếu buộc phải duy trì lời gọi tạm thời, suppression tương ứng là `@SuppressWarnings("removal")` ở phạm vi nhỏ và có lý do; cách ưu tiên vẫn là chuyển sang API thay thế.

### Bài 3: Hoàn thiện thông báo

Giả sử phương thức cũ `long shipping(long vnd)` được thay bằng `long calculateShippingFee(long vnd)` từ phiên bản 2.5. Hai phương thức có cùng đơn vị và quy tắc tính. Hãy viết annotation và Javadoc phù hợp.

**Đáp án tham khảo:**

```java
/**
 * Tính phí vận chuyển qua tên gọi cũ.
 *
 * @deprecated Từ phiên bản 2.5, dùng
 *             {@link #calculateShippingFee(long)}.
 *             Đơn vị và hành vi được giữ nguyên.
 */
@Deprecated(since = "2.5", forRemoval = false)
public static long shipping(long vnd) {
    return calculateShippingFee(vnd);
}
```

Đoạn trên là phương thức đặt trong cùng lớp có khai báo `calculateShippingFee(long)`. Nếu chính sách đã công bố sẽ loại bỏ `shipping`, cần cập nhật `forRemoval` và hướng dẫn tương ứng.

### Bài 4: Đánh giá tương thích

Một nhóm xóa phương thức cũ sau khi đã đánh dấu `@Deprecated`. Một ứng dụng khác vẫn chạy bytecode biên dịch từ phiên bản trước và sử dụng phương thức này.

**Đáp án:** Có nguy cơ `NoSuchMethodError` hoặc lỗi tương thích khác khi chạy với phiên bản thư viện mới, tùy cách mã cũ liên kết đến API. Việc đã đánh dấu `@Deprecated` không tự làm mã ứng dụng được nâng cấp. Cần chính sách phát hành và migration có thể thực hiện được.

### Bài 5: Chọn cách xử lý

Trong quá trình nâng cấp có một adapter duy nhất còn gọi API ordinary deprecated; phần còn lại của hệ thống đã chuyển sang API mới. Có nên đặt `@SuppressWarnings("deprecation")` lên toàn bộ module?

**Đáp án:** Không. Nếu adapter buộc phải tồn tại, áp dụng suppression ở phạm vi phương thức/khai báo phù hợp, mô tả lý do và theo dõi việc loại bỏ adapter. Như vậy cảnh báo mới ở các vị trí khác vẫn xuất hiện.

## 13. Tài liệu đối chiếu

- [Java SE 25 API — Deprecated](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Deprecated.html): ý nghĩa `since`, `forRemoval`, retention và cách kết hợp với Javadoc.
- [Java Language Specification — `9.6.4.6 @Deprecated](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.6): ordinary/terminal deprecation và quy tắc phát cảnh báo.
- [Java Language Specification — `9.6.4.5 @SuppressWarnings](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.5): phân biệt nhóm cảnh báo `deprecation` và `removal`.
- [Oracle — How to Deprecate APIs](https://docs.oracle.com/en/java/javase/25/core/how-deprecate-apis.html): kết hợp annotation với thẻ Javadoc và chính sách thông báo API.
- [Java SE 25 API — SuppressWarnings](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/SuppressWarnings.html): phạm vi và ý nghĩa của việc suppression cảnh báo.

**Ghi nhớ:** `@Deprecated` đánh dấu một phần tử API mà người dùng nên ngừng phụ thuộc; `since` cho biết thời điểm bắt đầu deprecated và `forRemoval` thể hiện ý định loại bỏ. Để thông báo vòng đời API có giá trị, phải kết hợp metadata, Javadoc, API thay thế, chính sách phát hành và kiểm tra tương thích trong quá trình chuyển đổi.
