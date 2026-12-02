# Kiểm tra constructor và mô hình dữ liệu bất biến

> Bài thực hành tích hợp, cập nhật ngày 29-11-2026. Ví dụ dùng record, pattern matching với `instanceof` và các API Java SE đã ổn định; có thể biên dịch bằng JDK 27 với `--release 17`. Không cần preview hoặc incubator feature.

Mục tiêu là xây dựng một mô hình đơn hàng không thể bị thay đổi ngoài ý muốn sau khi khởi tạo. Bài tập sử dụng constructor để bảo vệ invariant, record cho value object, defensive copy cho dữ liệu mutable, và `equals()`/`hashCode()` theo giá trị. Cuối bài có chương trình tự kiểm tra các trường hợp hợp lệ, không hợp lệ và những nỗ lực sửa dữ liệu sau khi object được tạo.

## 1. Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

- Chọn giữa record và class có constructor để biểu diễn domain object.
- Kiểm tra dữ liệu ngay trong constructor trước khi object được sử dụng.
- Phân biệt immutable reference, shallow immutability và deep immutability.
- Sao chép dữ liệu mutable khi nhận vào và khi trả ra.
- Hiểu vì sao `List.copyOf()` không tự làm các phần tử bên trong trở thành immutable.
- Cài đặt `equals()` và `hashCode()` đúng với field mảng trong record.
- Viết test cho constructor lỗi, mutation attempt và collection semantics.

## 2. Bài toán: một đơn hàng phải giữ nguyên sau khi tạo

Hệ thống cần lưu một đơn hàng gồm:

| Thuộc tính | Kiểu | Invariant |
| --- | --- | --- |
| `id` | `String` | Không null, không rỗng hoặc chỉ chứa khoảng trắng |
| `lines` | `List<OrderLine>` | Không null, không rỗng, không chứa null |
| `createdAt` | `Date` | Không null; giá trị thời gian không được thay đổi từ bên ngoài |
| `checksum` | `byte[]` | Không null, đúng 32 byte; nội dung không được thay đổi từ bên ngoài |

Mỗi `OrderLine` có `sku`, `quantity` và `unitPriceUsd`:

- SKU phải có nội dung.
- Số lượng phải lớn hơn 0.
- Đơn giá USD không âm và có tối đa hai chữ số thập phân.

Giả sử `OrderLine` là value object bất biến. `String` và `BigDecimal` đều immutable; các component của record không được phép tham chiếu tới object mutable có thể bị thay đổi từ ngoài.

## 3. Phân tích thiết kế trước khi viết code

### Chọn record cho value object

Record phù hợp với kiểu dữ liệu chủ yếu mang giá trị, có tập component cố định và không cần thay đổi state sau khi tạo. Record tự cung cấp accessor, `equals()`, `hashCode()` và `toString()` dựa trên component.

Record không tự động làm object graph bất biến. Component của record là field `final`, nhưng nếu component tham chiếu tới `Date`, array hoặc collection mutable thì nội dung vẫn có thể bị thay đổi. Record cũng không tự sao chép các đối tượng đầu vào.

### Chọn constructor để bảo vệ invariant

Compact canonical constructor của record cho phép kiểm tra và chuẩn hóa tham số trước khi các component được gán. Nếu kiểm tra thất bại, constructor ném exception và object không được tạo thành công.

Quy tắc thực hiện:

1. Kiểm tra null và dữ liệu bắt buộc.
2. Kiểm tra invariant nghiệp vụ.
3. Chuẩn hóa giá trị nếu domain có quy tắc chuẩn hóa rõ ràng.
4. Sao chép các giá trị mutable vào vùng lưu trữ riêng.
5. Không để `this` thoát ra ngoài trước khi constructor hoàn tất.

### Defensive copy ở cả hai chiều

Với dữ liệu mutable, chỉ sao chép khi nhận vào là chưa đủ. Nếu accessor trả về tham chiếu nội bộ, caller vẫn có thể sửa state của object.

| Dữ liệu | Khi nhận vào | Khi trả ra |
| --- | --- | --- |
| `List<OrderLine>` | `List.copyOf(input)` | Có thể trả trực tiếp vì list không sửa được và phần tử immutable |
| `Date` | `new Date(input.getTime())` | Trả một `new Date(...)` khác |
| `byte[]` | `input.clone()` | Trả `checksum.clone()` |

Đối với list, `List.copyOf()` tạo một snapshot không sửa được của cấu trúc collection đầu vào; API không cam kết luôn tạo một instance list mới nếu input vốn đã không sửa được. Nó chỉ là shallow copy: các phần tử bên trong vẫn là cùng object. Vì `OrderLine` được thiết kế immutable nên trong bài tập này việc sao chép nông là đủ để tạo một object graph không bị sửa từ bên ngoài.

## 4. Ví dụ đối chứng: shallow copy chưa phải deep immutability

Đoạn code sau cố ý tạo một snapshot có list không sửa được nhưng phần tử vẫn mutable:

```java
import java.util.List;

public class ShallowCopyDemo {
    private static final class MutableLabel {
        private String value;

        MutableLabel(String value) {
            this.value = value;
        }

        String value() {
            return value;
        }

        void rename(String value) {
            this.value = value;
        }
    }

    private record ShallowSnapshot(List<MutableLabel> labels) {
        ShallowSnapshot {
            labels = List.copyOf(labels);
        }
    }

    public static void main(String[] args) {
        MutableLabel label = new MutableLabel("draft");
        ShallowSnapshot snapshot = new ShallowSnapshot(List.of(label));

        label.rename("changed");
        System.out.println(snapshot.labels().get(0).value()); // changed
    }
}
```

`List.copyOf()` ngăn caller thêm hoặc xóa phần tử thông qua list đã trả về, nhưng không ngăn caller sửa `MutableLabel`. Snapshot vẫn quan sát được giá trị mới. Đây là shallow immutability.

Để có deep immutability, cần bảo đảm các object con cũng immutable, hoặc sao chép sâu từng phần tử vào một biểu diễn immutable. Sao chép sâu không phải lúc nào cũng đơn giản: cần quyết định cách xử lý object graph có chu kỳ, shared reference, subclass và identity. Trong domain model, dùng value object immutable làm phần tử thường là giải pháp rõ ràng hơn.

## 5. Yêu cầu triển khai

Tạo một file `ImmutableOrderExercise.java` với một public class cùng tên. Bên trong file:

1. Tạo record `OrderLine` và kiểm tra SKU, quantity, đơn giá.
2. Tạo record `PurchaseOrder` với bốn component đã nêu.
3. Trong constructor của `PurchaseOrder`, dùng `List.copyOf`, copy `Date` và clone `byte[]`.
4. Override accessor của `Date` và `byte[]` để trả defensive copy.
5. Override `equals()` và `hashCode()` để so sánh nội dung array, không so sánh identity của array.
6. Viết các hàm test đơn giản không phụ thuộc JUnit để có thể chạy file độc lập.
7. Chứng minh mutation từ input và từ accessor không làm thay đổi object.
8. Chứng minh hai object có cùng giá trị có thể dùng đúng trong `HashSet`.

### Mã tham khảo hoàn chỉnh

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public class ImmutableOrderExercise {

    // Bài tập giả định đơn giá được biểu diễn bằng USD.
    public record OrderLine(String sku, int quantity, BigDecimal unitPriceUsd) {
        OrderLine {
            sku = requireText(sku, "sku");

            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity phải lớn hơn 0");
            }

            Objects.requireNonNull(unitPriceUsd, "unitPriceUsd");
            try {
                unitPriceUsd = unitPriceUsd.setScale(2, RoundingMode.UNNECESSARY);
            } catch (ArithmeticException ex) {
                throw new IllegalArgumentException(
                        "unitPriceUsd chỉ được có tối đa hai chữ số thập phân", ex);
            }

            if (unitPriceUsd.signum() < 0) {
                throw new IllegalArgumentException("unitPriceUsd không được âm");
            }
        }
    }

    public record PurchaseOrder(
            String id,
            List<OrderLine> lines,
            Date createdAt,
            byte[] checksum) {

        public PurchaseOrder {
            id = requireText(id, "id");

            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("lines không được rỗng");
            }

            Objects.requireNonNull(createdAt, "createdAt");
            createdAt = new Date(createdAt.getTime());

            Objects.requireNonNull(checksum, "checksum");
            checksum = checksum.clone();
            if (checksum.length != 32) {
                throw new IllegalArgumentException("checksum phải có đúng 32 byte");
            }
        }

        // Date mutable: không để lộ tham chiếu nội bộ.
        @Override
        public Date createdAt() {
            return new Date(createdAt.getTime());
        }

        // Array mutable: mỗi lần truy cập trả một bản sao.
        @Override
        public byte[] checksum() {
            return checksum.clone();
        }

        // Record mặc định so sánh array theo identity; cần so sánh theo nội dung.
        @Override
        public boolean equals(Object other) {
            if (this == other) {
                return true;
            }
            if (!(other instanceof PurchaseOrder that)) {
                return false;
            }
            return id.equals(that.id)
                    && lines.equals(that.lines)
                    && createdAt.equals(that.createdAt)
                    && Arrays.equals(checksum, that.checksum);
        }

        @Override
        public int hashCode() {
            int result = Objects.hash(id, lines, createdAt);
            return 31 * result + Arrays.hashCode(checksum);
        }

        // Không in byte checksum ra log hoặc chuỗi hiển thị.
        @Override
        public String toString() {
            return "PurchaseOrder[id=" + id
                    + ", lineCount=" + lines.size()
                    + ", createdAt=" + createdAt
                    + ", checksumLength=" + checksum.length + "]";
        }
    }

    // Ví dụ cố ý mutable để chứng minh List.copyOf chỉ là shallow copy.
    private static final class MutableLabel {
        private String value;

        MutableLabel(String value) {
            this.value = Objects.requireNonNull(value);
        }

        String value() {
            return value;
        }

        void rename(String value) {
            this.value = Objects.requireNonNull(value);
        }
    }

    private record ShallowSnapshot(List<MutableLabel> labels) {
        ShallowSnapshot {
            labels = List.copyOf(labels);
        }
    }

    private static String requireText(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " không được rỗng");
        }
        return value;
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError("FAIL: " + description);
        }
        System.out.println("PASS: " + description);
    }

    private static void expectThrows(
            Class<? extends RuntimeException> expectedType,
            Runnable action,
            String description) {
        try {
            action.run();
        } catch (RuntimeException actual) {
            if (expectedType.isInstance(actual)) {
                System.out.println("PASS: " + description);
                return;
            }
            throw new AssertionError(
                    "Expected " + expectedType.getSimpleName()
                            + " but got " + actual.getClass().getSimpleName(), actual);
        }
        throw new AssertionError("Expected " + expectedType.getSimpleName()
                + ": " + description);
    }

    private static byte[] checksumWithFirstByte(int firstByte) {
        byte[] value = new byte[32];
        value[0] = (byte) firstByte;
        return value;
    }

    private static void runChecks() {
        OrderLine line = new OrderLine(
                "SKU-100", 2, new BigDecimal("12.5"));

        List<OrderLine> inputLines = new ArrayList<>();
        inputLines.add(line);
        Date inputDate = new Date(1_700_000_000_000L);
        byte[] inputChecksum = checksumWithFirstByte(42);

        PurchaseOrder order = new PurchaseOrder(
                "PO-1001", inputLines, inputDate, inputChecksum);

        // Thay đổi các input sau constructor không làm đổi order.
        inputLines.clear();
        inputDate.setTime(0L);
        inputChecksum[0] = 0;

        check(order.lines().size() == 1,
                "constructor tách cấu trúc list khỏi input");
        check(order.createdAt().getTime() == 1_700_000_000_000L,
                "constructor copy Date đầu vào");
        check(order.checksum()[0] == 42,
                "constructor clone byte array đầu vào");

        expectThrows(UnsupportedOperationException.class,
                () -> order.lines().add(line),
                "lines không cho phép thêm phần tử");

        Date exposedDate = order.createdAt();
        exposedDate.setTime(0L);
        check(order.createdAt().getTime() == 1_700_000_000_000L,
                "accessor Date trả defensive copy");

        byte[] exposedChecksum = order.checksum();
        exposedChecksum[0] = 0;
        check(order.checksum()[0] == 42,
                "accessor checksum trả defensive copy");

        MutableLabel mutableLabel = new MutableLabel("draft");
        ShallowSnapshot snapshot = new ShallowSnapshot(List.of(mutableLabel));
        mutableLabel.rename("changed");
        check(snapshot.labels().get(0).value().equals("changed"),
                "List.copyOf không làm phần tử mutable trở thành immutable");

        PurchaseOrder equalOrder = new PurchaseOrder(
                "PO-1001",
                List.of(new OrderLine(
                        "SKU-100", 2, new BigDecimal("12.50"))),
                new Date(1_700_000_000_000L),
                checksumWithFirstByte(42));

        check(order.equals(equalOrder),
                "hai order có cùng giá trị được xem là bằng nhau");
        check(order.hashCode() == equalOrder.hashCode(),
                "hai order bằng nhau có cùng hashCode");

        Set<PurchaseOrder> orders = new HashSet<>();
        orders.add(order);
        check(orders.contains(equalOrder),
                "HashSet tìm được order tương đương theo giá trị");

        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder(" ", List.of(line),
                        new Date(), checksumWithFirstByte(1)),
                "từ chối order id rỗng");
        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder("PO-2", List.of(),
                        new Date(), checksumWithFirstByte(1)),
                "từ chối order không có line");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine(" ", 1, new BigDecimal("1.00")),
                "từ chối SKU rỗng");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 0, new BigDecimal("1.00")),
                "từ chối quantity không dương");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 1, new BigDecimal("-1.00")),
                "từ chối đơn giá âm");
        expectThrows(IllegalArgumentException.class,
                () -> new OrderLine("SKU-2", 1, new BigDecimal("1.234")),
                "từ chối đơn giá vượt độ chính xác hai chữ số");
        expectThrows(IllegalArgumentException.class,
                () -> new PurchaseOrder("PO-3", List.of(line),
                        new Date(), new byte[16]),
                "từ chối checksum không đủ 32 byte");

        System.out.println("All checks passed.");
    }

    public static void main(String[] args) {
        runChecks();
    }
}
```

## 6. Chạy bài thực hành

Lưu code trên thành `ImmutableOrderExercise.java`. Mở terminal tại thư mục chứa file và dùng JDK 27:

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out ImmutableOrderExercise.java
java -cp out ImmutableOrderExercise
```

`--release 17` xác nhận bài tập chỉ dùng các tính năng đã ổn định trong Java 17 trở xuống, đồng thời có thể chạy trên JDK 27. Không cần `--enable-preview`.

### Kết quả mong đợi

Chương trình in các dòng `PASS` cho từng phép kiểm tra, kết thúc bằng:

```text
All checks passed.
```

Nếu một invariant bị bỏ qua, defensive copy thiếu hoặc `equals()`/`hashCode()` sai, ít nhất một kiểm tra sẽ ném `AssertionError` và chương trình kết thúc với lỗi.

## 7. Câu hỏi phân tích sau khi chạy

1. Nếu bỏ `List.copyOf(lines)` và chỉ lưu tham chiếu `lines`, test nào sẽ thất bại sau khi gọi `inputLines.clear()`? Vì sao?
2. Nếu chỉ clone `checksum` trong constructor nhưng accessor trả mảng nội bộ, test nào sẽ phát hiện lỗi?
3. Vì sao `Date` cần copy cả lúc nhận vào lẫn lúc trả ra, trong khi `String` không cần?
4. Vì sao `List.copyOf()` không đủ nếu `OrderLine` chứa một `Date` mutable và trả trực tiếp Date đó?
5. Record tự sinh `equals()` và `hashCode()`. Vì sao `PurchaseOrder` vẫn phải override hai method này khi có component `byte[]`?
6. Vì sao hai `BigDecimal` có giá trị số học bằng nhau nhưng scale khác nhau có thể không bằng nhau theo `equals()`? Việc chuẩn hóa scale trong constructor giải quyết vấn đề nào?
7. Nếu domain cần giữ thứ tự dòng hàng, vì sao không nên thay `List` bằng `Set` chỉ để loại trùng?
8. Nếu object có vòng tham chiếu hoặc nhiều field cùng trỏ đến một object mutable, deep copy cần bảo toàn identity như thế nào?

## 8. Bài mở rộng

Sau khi bài cơ bản chạy thành công, hãy tự mở rộng:

- Thêm `customerId` và kiểm tra format theo quy tắc domain.
- Thêm `status` dưới dạng enum và quy định chuyển trạng thái hợp lệ bằng một method tạo object mới.
- Tạo method `withStatus(newStatus)` trả về `PurchaseOrder` mới, không sửa object cũ.
- Thêm `totalAmount()` bằng `BigDecimal` và kiểm tra tổng không âm.
- Viết test xác nhận hai order khác nhau ở một component bất kỳ không bằng nhau.
- Thử thay `Date` bằng `Instant` để loại bỏ mutable date object nếu domain chỉ cần lưu thời điểm tuyệt đối.
- Thử thay `byte[] checksum` bằng một value type immutable chuyên biệt; so sánh độ đơn giản của API và chi phí sao chép.

Không cần deep-copy mọi object một cách máy móc. Hãy phân tích object graph: immutable value có thể chia sẻ an toàn; mutable input phải được copy hoặc chuyển đổi; collection cần bảo vệ cấu trúc; phần tử mutable cần được làm immutable hoặc copy sâu theo hợp đồng domain.

## 9. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Constructor bảo vệ invariant | Các test invalid construction đều ném đúng exception |
| List không bị thay đổi từ ngoài | Sửa list đầu vào không ảnh hưởng order; accessor không cho sửa cấu trúc |
| Mutable input được copy | Thay `Date`/`byte[]` đầu vào không đổi state |
| Accessor không làm lộ state | Sửa `Date`/`byte[]` trả về không đổi state |
| Deep immutability được hiểu đúng | Có test đối chứng cho shallow snapshot với phần tử mutable |
| Equality theo giá trị | Object tương đương có `equals()` true và `hashCode()` bằng nhau |
| Collection contract đúng | `HashSet` tìm được object tương đương |
| Mã chạy được trên JDK mục tiêu | `javac --release 17` và `java` hoàn tất với `All checks passed.` |

## Tài liệu tham khảo

- [Java SE 27 — Record Classes](https://docs.oracle.com/en/java/javase/27/language/records.html)
- [Java SE 27 — `Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html)
- [Java SE 27 — `List.copyOf`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html#copyOf(java.util.Collection))
- [Java SE 27 — `Object.equals`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#equals(java.lang.Object))
- [Java SE 27 — `Object.hashCode`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Object.html#hashCode())
- [Java SE 27 — `BigDecimal`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE 27 — `Date`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Date.html)
- [Java Language Specification — Record Classes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html#jls-8.10)
