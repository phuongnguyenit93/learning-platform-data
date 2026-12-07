# Sao chép phòng vệ với mảng, danh sách và thuộc tính lồng nhau

Một lớp Java có các trường `private final` chưa chắc là bất biến. Nếu trường đó trỏ đến **mảng**, **danh sách có thể sửa** hoặc một **đối tượng lồng nhau có setter**, mã bên ngoài vẫn có thể thay đổi dữ liệu mà lớp đang lưu giữ. **Sao chép phòng vệ** (*defensive copying*) là kỹ thuật tạo dữ liệu độc lập tại các ranh giới nhận/trả tham chiếu, nhằm ngăn những thay đổi ngoài ý muốn phá vỡ bất biến của một đối tượng.

Bài này thuộc chương **Mô hình dữ liệu Java** trong module **`FUNCTIONAL_PROGRAMMING`**. Ở góc nhìn lập trình hàm, việc giữ dữ liệu bất biến giúp các phép biến đổi, hàm thuần và thao tác hợp thành dễ suy luận hơn: nếu một hàm được truyền một bản ghi đơn hàng, nó có thể tin rằng đơn hàng không âm thầm đổi trạng thái giữa các bước xử lý. Sao chép phòng vệ là một công cụ thực tế để tiếp cận tính bất biến đó khi làm việc với các cấu trúc Java vốn cho phép sửa dữ liệu.

Sau bài học, bạn có thể:

- Nhận diện **rò rỉ tham chiếu** ở constructor, setter, accessor/getter và trong các đối tượng lồng nhau.
- Biết khi nào dùng `clone()`/`Arrays.copyOf` cho mảng, `List.copyOf` cho danh sách, và khi nào cần **sao chép sâu theo mô hình**.
- Phân biệt một **bản sao dữ liệu**, một **view không cho phép sửa**, và một đối tượng thực sự **bất biến sâu**.
- Xây dựng một đối tượng Java 17 có mảng, danh sách và thuộc tính lồng nhau nhưng không bị sửa qua các tham chiếu đầu vào hoặc đầu ra.
- Hiểu giới hạn của `record`, `final`, `List.copyOf` và chi phí hiệu năng của việc tạo bản sao.

## 1. Bản chất vấn đề: tham chiếu có thể bị chia sẻ

Trong Java, biến thuộc kiểu tham chiếu giữ **tham chiếu đến đối tượng**, không tự động sao chép toàn bộ đối tượng khi gán hoặc truyền đối số.

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("A"));
List<String> alias = original;

alias.add("B");

System.out.println(original); // [A, B]
System.out.println(alias == original); // true
```

Hai tên `original` và `alias` cùng chỉ vào một `ArrayList`. Thay đổi qua tên nào cũng được quan sát qua tên còn lại. Đây là **aliasing**.

Hình dung:

```mermaid
flowchart LR
    A["Biến original"] --> L["ArrayList có thể sửa"]
    B["Biến alias"] --> L
    L --> X["A"]
    L --> Y["B"]
```

Khi một constructor lưu trực tiếp tham chiếu được truyền vào, nó vô tình giữ một **đường truy cập đến trạng thái do bên gọi sở hữu**:

```java
final class UnsafeOrder {
    private final List<String> itemCodes;

    UnsafeOrder(List<String> itemCodes) {
        this.itemCodes = itemCodes; // Chỉ sao chép tham chiếu!
    }

    List<String> itemCodes() {
        return itemCodes; // Trả lại tham chiếu bên trong!
    }
}
```

Kiểm tra:

```java
List<String> supplied = new ArrayList<>(List.of("BOOK"));
UnsafeOrder order = new UnsafeOrder(supplied);

supplied.add("PEN");            // Sửa sau khi xây dựng
order.itemCodes().clear();      // Sửa qua accessor

System.out.println(supplied); // []
```

Dù `itemCodes` là trường `private final`, nội dung của danh sách vẫn thay đổi. Từ khóa `final` chỉ ngăn **gán lại trường** sang một danh sách khác; nó không ngăn các thao tác `add`, `remove` hoặc `clear` trên đối tượng đang được tham chiếu.

## 2. Bốn con đường rò rỉ tham chiếu thường gặp

| Ranh giới | Cách dữ liệu bị rò rỉ | Biện pháp |
| --- | --- | --- |
| **Nhận vào constructor** | Lưu thẳng mảng hoặc danh sách do bên gọi truyền vào | Sao chép trước khi lưu |
| **Nhận qua setter/update** | Ghi đè trường bằng đối tượng có thể sửa bên ngoài | Sao chép đầu vào, hoặc trả một bản thể mới |
| **Trả qua getter/accessor** | Đưa tham chiếu mutable bên trong ra ngoài | Trả bản sao hoặc view bất biến nếu các phần tử đã an toàn |
| **Qua cấu trúc lồng nhau** | Danh sách có phần tử mutable; map có value là danh sách mutable | Sao chép đúng các cấp chứa dữ liệu có thể thay đổi |

Một lớp bất biến về **hành vi quan sát được** cần bảo vệ mọi đường làm thay đổi trạng thái của nó. Chỉ xử lý constructor mà quên getter, hoặc chỉ bọc danh sách ngoài mà để phần tử bên trong có setter, là chưa đủ.

Có thể mô tả nguyên tắc hai chiều:

```text
Dữ liệu từ bên gọi                 Đối tượng lưu giữ
      │                                 │
      └── bản sao đầu vào ────────────►  │
                                        │
      ◄────────── bản sao đầu ra ───────┘
             (khi dữ liệu mutable)
```

**Không phải mọi giá trị đều cần sao chép.** `String`, `Integer`, `LocalDate` và nhiều kiểu giá trị bất biến khác có thể được chia sẻ tham chiếu một cách an toàn nếu bản thân đối tượng không thể bị sửa. Mục tiêu là bảo vệ **trạng thái có thể đổi**, không phải sao chép máy móc mọi trường.

## 3. Mảng: sao chép lúc nhận và lúc trả

Mảng Java có thể thay đổi phần tử dù biến tham chiếu được khai báo `final`:

```java
final byte[] signature = {1, 2, 3};
signature[0] = 99; // Hợp lệ
```

Vì vậy, một lớp giữ mảng cần sao chép ở **cả constructor lẫn accessor**.

```java
import java.util.Arrays;
import java.util.Objects;

public final class DocumentDigest {
    private final byte[] digest;

    public DocumentDigest(byte[] source) {
        Objects.requireNonNull(source, "source");
        this.digest = source.clone();
        // Hoặc: Arrays.copyOf(source, source.length)
    }

    public byte[] digest() {
        return digest.clone();
        // Không trả trực tiếp trường digest.
    }

    public int size() {
        return digest.length;
    }
}
```

Dùng thử:

```java
byte[] input = {1, 2, 3};
DocumentDigest saved = new DocumentDigest(input);

input[0] = 9;                  // Không ảnh hưởng saved
byte[] extracted = saved.digest();
extracted[1] = 8;              // Không ảnh hưởng saved

System.out.println(Arrays.toString(saved.digest()));
// [1, 2, 3]
```

Ở đây `clone()` tạo một **mảng mới** chứa các phần tử của mảng cũ. Với mảng nguyên thủy như `byte[]`, bản sao này đủ để tách trạng thái của từng phần tử vì phần tử là giá trị nguyên thủy.

### 3.1. `Arrays.copyOf` và `clone()` khác gì?

```java
import java.util.Arrays;

int[] numbers = {10, 20, 30};

int[] copied1 = numbers.clone();
int[] copied2 = Arrays.copyOf(numbers, numbers.length);

System.out.println(Arrays.equals(numbers, copied1)); // true
System.out.println(numbers == copied1);              // false
```

- `clone()` sao chép mảng thành một mảng **cùng kiểu, cùng độ dài**.
- `Arrays.copyOf(array, length)` cho phép chỉ định độ dài; nếu dài hơn, các vị trí bổ sung nhận giá trị mặc định theo kiểu phần tử.
- Cả hai đều sao chép **một cấp mảng**; với mảng chứa tham chiếu, phần tử vẫn có thể trỏ đến cùng các đối tượng.

Khi không cần thay độ dài, `array.clone()` ngắn gọn. Khi cần điều chỉnh độ dài có chủ đích, `Arrays.copyOf` thể hiện điều đó rõ hơn.

### 3.2. Mảng của đối tượng: bản sao một cấp chưa đủ

```java
import java.util.Arrays;

StringBuilder[] builders = {
    new StringBuilder("A"),
    new StringBuilder("B")
};

StringBuilder[] shallowCopy = builders.clone();
builders[0].append("!");

System.out.println(shallowCopy[0]); // A!
System.out.println(shallowCopy == builders); // false
System.out.println(shallowCopy[0] == builders[0]); // true
```

Mảng ngoài đã khác nhau, nhưng từng `StringBuilder` vẫn được chia sẻ. Nếu mô hình cần **snapshot độc lập**, phải tạo bản sao phù hợp cho từng phần tử:

```java
String[] snapshot = Arrays.stream(builders)
        .map(StringBuilder::toString)
        .toArray(String[]::new);

// Mỗi phần tử snapshot giờ là String bất biến.
System.out.println(Arrays.toString(snapshot)); // [A!, B]
```

Đây không phải chỉ thay `clone()` bằng một hàm “deepClone” tổng quát. Ta chủ động **chuyển từ kiểu mutable sang kiểu giá trị bất biến** theo nhu cầu nghiệp vụ.

### 3.3. Mảng nhiều chiều

```java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

int[][] shallow = matrix.clone();
matrix[0][0] = 99;

System.out.println(shallow[0][0]); // 99
```

`int[][]` là mảng các tham chiếu đến `int[]`. Sao chép mảng ngoài không sao chép các hàng. Với mảng hai chiều mà mỗi hàng là `int[]`, có thể tạo snapshot như sau:

```java
int[][] deep = Arrays.stream(matrix)
        .map(int[]::clone)
        .toArray(int[][]::new);

matrix[0][0] = 7;
System.out.println(deep[0][0]); // 99: giữ giá trị lúc copy
```

Ví dụ giả định các hàng không `null`. Đối với dữ liệu nhiều cấp phức tạp hơn, cần xác định rõ những cấp chứa giá trị mutable và tạo bản sao tương ứng.

## 4. Danh sách: `List.copyOf` và `Collections.unmodifiableList`

Java có hai thao tác dễ gây nhầm:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> snapshot = List.copyOf(source);
List<String> unmodifiableView = Collections.unmodifiableList(source);

source.add("B");

System.out.println(snapshot);         // [A]
System.out.println(unmodifiableView); // [A, B]
```

**`List.copyOf(source)`** tạo một danh sách không cho phép sửa, thể hiện **snapshot của các phần tử tại thời điểm gọi**. Java có thể tái sử dụng một đối tượng danh sách vốn đã không cho sửa; điều được bảo đảm là hành vi snapshot về **các tham chiếu phần tử**, không phải luôn cấp phát một đối tượng mới.

**`Collections.unmodifiableList(source)`** trả về một **view không cho sửa qua view**. Nếu mã còn giữ `source` và tiếp tục sửa nó, view vẫn phản ánh những thay đổi ấy. Vì vậy, chỉ bọc trực tiếp tham chiếu bên ngoài bằng `unmodifiableList` là **chưa phải sao chép phòng vệ**.

Có thể tạo snapshot và view an toàn theo cách thủ công:

```java
List<String> safeView = Collections.unmodifiableList(
        new ArrayList<>(source)
);
```

Ở đây `new ArrayList<>(source)` tạo danh sách ngoài mới, còn `unmodifiableList` ngăn sửa qua tham chiếu được công bố. Điều kiện: không để tham chiếu đến bản `ArrayList` mới lọt ra ngoài.

### 4.1. `List.copyOf` không sao chép sâu

```java
import java.util.ArrayList;
import java.util.List;

StringBuilder item = new StringBuilder("book");
List<StringBuilder> source = new ArrayList<>(List.of(item));

List<StringBuilder> snapshot = List.copyOf(source);

source.clear();     // Không đổi kích thước snapshot
item.append("-new"); // Vẫn sửa phần tử được chia sẻ!

System.out.println(snapshot.get(0)); // book-new
```

Bản thân `snapshot` không cho phép `add` hoặc `remove`, nhưng phần tử `StringBuilder` vẫn mutable. Nếu muốn một snapshot thực sự ổn định, có thể chuyển phần tử sang kiểu bất biến:

```java
List<String> itemNames = source.stream()
        .map(StringBuilder::toString)
        .toList();
```

Ở ví dụ này, `source` đã bị xóa nên `itemNames` sẽ rỗng; trong ứng dụng thật, phép ánh xạ phải diễn ra **trước khi bên ngoài tiếp tục sửa nguồn**, và có thể cần phối hợp đồng bộ khi có nhiều luồng. Điều cần học là nguyên tắc **sao chép cả phần tử mutable**, không phải thứ tự các lệnh ở ví dụ tách biệt.

### 4.2. Null và thứ tự phần tử

`List.copyOf` không chấp nhận phần tử `null` và sẽ ném `NullPointerException` nếu nguồn có `null`. Nếu hợp đồng nghiệp vụ cho phép phần tử thiếu, hãy thiết kế biểu diễn rõ ràng thay vì đưa `null` vào `List.copyOf`.

Thứ tự các phần tử của `List.copyOf` theo đúng thứ tự của nguồn tại lúc sao chép. Với `Map.copyOf` và `Set.copyOf`, **không được dựa vào thứ tự lặp** nếu không có hợp đồng tương ứng; cần chọn cấu trúc khác nếu thứ tự thuộc về dữ liệu nghiệp vụ.

## 5. Thuộc tính lồng nhau: bản sao nông là nguồn lỗi phổ biến

Xét một hồ sơ có địa chỉ được biểu diễn bằng đối tượng mutable:

```java
final class MutableAddress {
    private String city;

    MutableAddress(String city) {
        this.city = city;
    }

    String city() {
        return city;
    }

    void setCity(String city) {
        this.city = city;
    }
}
```

Nếu một lớp lưu `MutableAddress` và getter trả lại chính đối tượng đó, thuộc tính lồng nhau có thể đổi bất cứ lúc nào:

```java
final class UnsafeProfile {
    private final MutableAddress address;

    UnsafeProfile(MutableAddress address) {
        this.address = address;
    }

    MutableAddress address() {
        return address;
    }
}

MutableAddress input = new MutableAddress("Hà Nội");
UnsafeProfile profile = new UnsafeProfile(input);

input.setCity("Đà Nẵng");
System.out.println(profile.address().city()); // Đà Nẵng

profile.address().setCity("Huế"); // Sửa từ phía getter
```

Giải pháp tốt thường là **chuyển đối tượng mutable thành giá trị bất biến** tại ranh giới:

```java
import java.util.Objects;

record AddressSnapshot(String city) {
    AddressSnapshot {
        Objects.requireNonNull(city, "city");
    }
}

AddressSnapshot snapshot = new AddressSnapshot(input.city());
// Đối tượng snapshot không có setter.
```

Trong Java 17, `record` giúp tạo lớp mang dữ liệu có trường `final`, accessor và các phương thức giá trị thông thường. Nếu các thành phần của record đều là giá trị bất biến (`String` trong ví dụ), snapshot ổn định hơn nhiều so với lưu thẳng đối tượng có setter.

Tuy vậy, **record không tự làm mọi thành phần bất biến sâu**. Nếu record chứa `List<MutableAddress>`, `Date` hoặc `byte[]`, các tham chiếu ấy vẫn có thể trỏ đến đối tượng mutable. Cần sao chép phòng vệ theo hợp đồng.

## 6. Record với mảng: sửa ở cả constructor và accessor

Một `record` không đủ an toàn nếu chỉ khai báo:

```java
record UnsafePayload(byte[] bytes) {}
```

Mã bên ngoài có thể sửa dữ liệu ở hai phía:

```java
byte[] raw = {1, 2};
UnsafePayload payload = new UnsafePayload(raw);

raw[0] = 9;           // Sửa qua biến được truyền vào
payload.bytes()[1] = 8; // Sửa qua accessor do record sinh

System.out.println(Arrays.toString(payload.bytes()));
// [9, 8]
```

Muốn record bảo vệ thành phần mảng, hãy sử dụng **compact canonical constructor** và override accessor:

```java
import java.util.Arrays;
import java.util.Objects;

record SafePayload(byte[] bytes) {
    SafePayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}

byte[] raw = {1, 2};
SafePayload payload = new SafePayload(raw);

raw[0] = 9;
payload.bytes()[1] = 8;

System.out.println(Arrays.toString(payload.bytes())); // [1, 2]
```

Trong **compact constructor**, lệnh `bytes = bytes.clone()` gán lại **tham số**; sau thân constructor, Java dùng tham số đó để khởi tạo trường cuối của record. Nhờ vậy, đối tượng lưu bản sao thay vì giữ tham chiếu ban đầu. Accessor `bytes()` trả **một bản sao nữa** để tránh lộ mảng bên trong.

### 6.1. Chú ý `equals` và `hashCode` của record có mảng

Vấn đề phòng vệ tham chiếu và vấn đề **ngữ nghĩa bằng nhau** là hai chuyện khác nhau. Record mặc định không thực hiện so sánh nội dung phần tử mảng như `Arrays.equals`:

```java
record RawArrayValue(byte[] bytes) {}

RawArrayValue a = new RawArrayValue(new byte[] {1, 2});
RawArrayValue b = new RawArrayValue(new byte[] {1, 2});

System.out.println(a.equals(b)); // false
System.out.println(Arrays.equals(a.bytes(), b.bytes())); // true
```

Vì các trường mảng được so sánh theo tham chiếu trong `equals` mặc định của record, hai mảng có cùng dữ liệu vẫn có thể được coi là khác nhau. Với `SafePayload` ở trên, việc clone cũng có nghĩa hai bản thể tạo riêng thường có mảng khác tham chiếu, dù nội dung bằng nhau.

Nếu **bằng nhau theo nội dung mảng** là yêu cầu nghiệp vụ, cần cài đặt `equals`/`hashCode` nhất quán bằng `Arrays.equals`/`Arrays.hashCode` hoặc chuyển sang một kiểu dữ liệu có hợp đồng giá trị phù hợp. Không nên giả định record tự cung cấp so sánh sâu cho mọi thành phần.

## 7. Bài toán nhiều cấp: đơn hàng với mảng, danh sách và thuộc tính lồng

Ta xây dựng một ví dụ Java 17 chạy độc lập để kết hợp tất cả nguyên tắc. Đơn hàng nhận từ một tầng bên ngoài có:

- `byte[] proof`: mã kiểm tra dạng byte, có thể bị sửa theo chỉ số.
- `List<MutableLine>`: danh sách có thể thêm/bớt và từng dòng hàng có thể sửa số lượng.
- `Map<String, List<String>>`: thuộc tính mở rộng chứa danh sách các nhãn; cả map và danh sách value có thể bị sửa.
- `MutableAddress`: địa chỉ giao hàng có setter.

Mục tiêu là tạo `OrderSnapshot` sao cho bất kỳ thay đổi nào qua dữ liệu đầu vào hoặc getter đều **không làm thay đổi trạng thái đã ghi nhận** của snapshot.

### 7.1. Ví dụ hoàn chỉnh

Mã sau đặt trong tệp Java `DefensiveCopyDemo.java`. Các lớp helper được khai báo lồng bên trong để ví dụ tự chứa:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class DefensiveCopyDemo {

    // DTO ở ranh giới bên ngoài: có thể thay đổi.
    static final class MutableLine {
        private final String sku;
        private int quantity;

        MutableLine(String sku, int quantity) {
            this.sku = sku;
            this.quantity = quantity;
        }

        String sku() {
            return sku;
        }

        int quantity() {
            return quantity;
        }

        void setQuantity(int quantity) {
            this.quantity = quantity;
        }
    }

    static final class MutableAddress {
        private String city;
        private String street;

        MutableAddress(String city, String street) {
            this.city = city;
            this.street = street;
        }

        String city() {
            return city;
        }

        String street() {
            return street;
        }

        void setCity(String city) {
            this.city = city;
        }
    }

    // Kiểu giá trị bên trong: các thành phần đều bất biến.
    record LineSnapshot(String sku, int quantity) {
        LineSnapshot {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record AddressSnapshot(String city, String street) {
        AddressSnapshot {
            Objects.requireNonNull(city, "city");
            Objects.requireNonNull(street, "street");
        }
    }

    static final class OrderSnapshot {
        private final byte[] proof;
        private final List<LineSnapshot> lines;
        private final Map<String, List<String>> attributes;
        private final AddressSnapshot shippingAddress;

        OrderSnapshot(
                byte[] proof,
                List<MutableLine> sourceLines,
                Map<String, List<String>> sourceAttributes,
                MutableAddress sourceAddress
        ) {
            // Mảng nguyên thủy: clone lúc nhận vào.
            this.proof = Objects.requireNonNull(
                    proof, "proof"
            ).clone();

            // Danh sách và từng phần tử mutable:
            // chuyển sang giá trị immutable trước khi giữ.
            this.lines = Objects.requireNonNull(
                    sourceLines, "sourceLines"
            ).stream()
             .map(line -> new LineSnapshot(
                     line.sku(),
                     line.quantity()
             ))
             .toList();

            // Copy cả Map lẫn List ở từng value.
            Map<String, List<String>> copy =
                    new LinkedHashMap<>();

            for (var entry : Objects.requireNonNull(
                    sourceAttributes, "sourceAttributes"
            ).entrySet()) {
                String key = Objects.requireNonNull(
                        entry.getKey(), "attribute key"
                );
                List<String> value = List.copyOf(
                        Objects.requireNonNull(
                                entry.getValue(),
                                "attribute value"
                        )
                );
                copy.put(key, value);
            }

            // Bọc bản map mới, không bọc trực tiếp map đầu vào.
            this.attributes = Collections.unmodifiableMap(copy);

            // Chuyển DTO địa chỉ mutable thành record bất biến.
            MutableAddress address = Objects.requireNonNull(
                    sourceAddress, "sourceAddress"
            );
            this.shippingAddress = new AddressSnapshot(
                    address.city(),
                    address.street()
            );
        }

        byte[] proof() {
            return proof.clone();
        }

        // LineSnapshot chỉ có String và int bất biến.
        List<LineSnapshot> lines() {
            return lines;
        }

        // Map không sửa được; mỗi List trong map cũng không sửa được;
        // String là bất biến.
        Map<String, List<String>> attributes() {
            return attributes;
        }

        AddressSnapshot shippingAddress() {
            return shippingAddress;
        }
    }

    public static void main(String[] args) {
        byte[] proof = {1, 2};
        MutableLine line = new MutableLine("BOOK", 2);
        List<MutableLine> lines = new ArrayList<>(List.of(line));

        List<String> tags = new ArrayList<>(List.of("priority"));
        Map<String, List<String>> attributes = new LinkedHashMap<>();
        attributes.put("tags", tags);

        MutableAddress address =
                new MutableAddress("Hà Nội", "Phố A");

        OrderSnapshot snapshot =
                new OrderSnapshot(proof, lines, attributes, address);

        // Bên gọi sửa tất cả nguồn dữ liệu sau khi tạo snapshot.
        proof[0] = 9;
        line.setQuantity(99);
        lines.clear();
        tags.add("changed");
        attributes.put("other", List.of("extra"));
        address.setCity("Đà Nẵng");

        // Snapshot vẫn phản ánh các giá trị đã chốt.
        System.out.println(Arrays.toString(snapshot.proof()));
        // [1, 2]

        System.out.println(snapshot.lines());
        // [LineSnapshot[sku=BOOK, quantity=2]]

        System.out.println(snapshot.attributes());
        // {tags=[priority]}

        System.out.println(snapshot.shippingAddress().city());
        // Hà Nội

        // Bên gọi thử sửa bản sao được trả từ getter.
        byte[] returned = snapshot.proof();
        returned[1] = 8;

        System.out.println(Arrays.toString(snapshot.proof()));
        // [1, 2]
    }
}
```

### 7.2. Vì sao có nơi copy và có nơi trả trực tiếp?

Bảng sau diễn giải **quyết định theo tính mutable ở từng cấp**, thay vì sao chép toàn bộ dữ liệu không phân biệt:

| Trường | Cách sao chép khi xây dựng | Getter | Vì sao? |
| --- | --- | --- | --- |
| `byte[] proof` | `clone()` | `clone()` | Mỗi phần tử mảng có thể bị ghi đè |
| `List<MutableLine>` | Chuyển từng phần tử sang `LineSnapshot`, `toList()` | Trả danh sách không sửa được | Snapshot chứa phần tử bất biến |
| `Map<String, List<String>>` | Sao chép Map, sao chép từng List, bọc Map mới | Trả map an toàn | Map và các List đều không cho sửa; String bất biến |
| `MutableAddress` | Tạo `AddressSnapshot` mới từ các trường | Trả record | Record chỉ chứa String bất biến |

`Stream.toList()` trong Java 17 trả danh sách không cho phép sửa. Nó phù hợp vì các phần tử `LineSnapshot` không có trạng thái mutable. Nếu vẫn giữ `MutableLine` thì `toList()` **không** đủ: người dùng có thể sửa `quantity` qua chính phần tử được chia sẻ.

Với `attributes`, việc dùng `LinkedHashMap` rồi `Collections.unmodifiableMap(copy)` giúp giữ thứ tự chèn của các khóa trong ví dụ, đồng thời không rò rỉ tham chiếu `copy` ra ngoài. Nếu không cần thứ tự lặp có thể chọn giải pháp khác, chẳng hạn `Map.copyOf` sau khi đã copy các value; không nên suy ra thứ tự lặp ổn định từ `Map.copyOf`.

### 7.3. Còn những điều gì chưa được bảo đảm?

`OrderSnapshot` bảo vệ **sự thay đổi qua tham chiếu** đối với dữ liệu đã được chụp. Nó không tự giải quyết:

- **Thay đổi đồng thời trong lúc sao chép:** nếu luồng khác sửa `lines`, `tags` hoặc `address` ngay trong constructor, ta có thể thấy dữ liệu không nhất quán hoặc gặp ngoại lệ từ collection. Muốn snapshot nguyên tử phải có quy tắc khóa, copy-on-write hoặc cơ chế chụp trạng thái có bảo đảm phù hợp.
- **Ràng buộc nghiệp vụ còn thiếu:** ví dụ không kiểm tra số lượng dòng tối đa, format mã sản phẩm hay nội dung của từng nhãn. Những điều đó cần được kiểm tra nếu thuộc hợp đồng.
- **Dữ liệu bị thay đổi bên ngoài trước khi sao chép:** bản sao chỉ giữ trạng thái mà chương trình quan sát lúc thực hiện thao tác copy.
- **Bảo mật và lưu trữ:** dữ liệu trong mảng không tự được mã hóa hay xóa an toàn khỏi bộ nhớ chỉ vì có bản sao.

Cụ thể, sao chép phòng vệ có thể giúp mô hình ổn định để dùng trong các hàm thuần và bước hợp thành, nhưng nó không phải một cơ chế giao dịch hay đồng bộ đa luồng hoàn chỉnh.

## 8. Sao chép sâu nên hiểu theo mô hình, không theo độ sâu cố định

Thuật ngữ **sao chép nông** (*shallow copy*) thường chỉ việc tạo container mới nhưng vẫn dùng cùng tham chiếu đến phần tử. **Sao chép sâu** (*deep copy*) nghĩa là không còn chia sẻ những **đối tượng mutable mà ranh giới cần bảo vệ**.

Ví dụ:

```text
List<MutableLine>
  ├── MutableLine("A", 1)
  └── MutableLine("B", 2)
```

Nếu chỉ dùng `new ArrayList<>(source)`, danh sách ngoài khác nhưng cả hai `MutableLine` vẫn chung tham chiếu. Muốn snapshot đơn hàng ổn định, có hai hướng:

1. **Sao chép đối tượng mutable:** tạo `new MutableLine(old.sku(), old.quantity())` cho từng phần tử, và tiếp tục phòng vệ ở getter nếu cần.
2. **Chuyển sang mô hình bất biến:** tạo `new LineSnapshot(old.sku(), old.quantity())` cho từng phần tử, rồi đặt vào một danh sách không sửa được.

Hướng thứ hai thường thuận lợi hơn khi xây mô hình giá trị trong lập trình hàm. Một `LineSnapshot` có thể được chia sẻ an toàn nếu tất cả thành phần của nó bất biến và không có đường sửa trạng thái từ bên ngoài.

Ví dụ với `Map<String, List<MutableLine>>`, ta cần đi qua **ít nhất** ba cấp có thể thay đổi: map, từng danh sách và từng dòng hàng. Với `Map<String, List<String>>`, chỉ cần bảo vệ map và từng danh sách vì `String` bất biến.

Bởi vậy, không có hàm sao chép sâu chung nào luôn đúng cho mọi mô hình. Dữ liệu có thể chứa vòng tham chiếu, đối tượng tài nguyên không thể sao chép (socket, transaction), hoặc yêu cầu duy trì quan hệ đồng nhất giữa các đối tượng. Cần xác định rõ **ownership**, điều gì được phép chia sẻ và điều gì phải độc lập.

## 9. Constructor, setter, getter: ranh giới nào quan trọng nhất?

Sao chép trong constructor giúp ngăn người gọi thay đổi dữ liệu **sau khi đưa vào**. Sao chép tại accessor giúp ngăn người gọi **nhận được đường sửa dữ liệu bên trong**.

Nếu lớp có setter, phải quyết định việc cập nhật trạng thái có phù hợp mô hình hay không:

```java
final class MutableSettings {
    private List<String> allowedRoles = List.of();

    void setAllowedRoles(List<String> newRoles) {
        allowedRoles = List.copyOf(newRoles);
    }

    List<String> allowedRoles() {
        return allowedRoles;
    }
}
```

Ví dụ này không phải đối tượng bất biến vì có setter, nhưng **mỗi lần cập nhật** vẫn tạo snapshot của danh sách đầu vào. Vì các phần tử là `String` bất biến, getter có thể trả danh sách không sửa được. Tránh việc người gọi sửa danh sách đã truyền vào rồi làm thay đổi trạng thái settings ngoài ý muốn.

Khi mục tiêu là mô hình bất biến hoàn toàn, có thể chọn phương thức `with...` trả đối tượng mới:

```java
import java.util.List;

record ImmutableSettings(List<String> allowedRoles) {
    ImmutableSettings {
        allowedRoles = List.copyOf(allowedRoles);
    }

    ImmutableSettings withAllowedRoles(List<String> next) {
        return new ImmutableSettings(next);
    }
}
```

Ở đây, record chỉ có một thành phần là danh sách String đã được sao chép và không sửa được. Mọi thay đổi trả một `ImmutableSettings` mới, nên dễ sử dụng trong một pipeline mà giá trị cũ vẫn cần giữ nguyên.

## 10. Các lựa chọn API liên quan và giới hạn

| API/cú pháp | Sao chép container? | Chặn sửa qua giá trị trả về? | Có tự sao chép phần tử mutable? |
| --- | --- | --- | --- |
| `array.clone()` | Có, một cấp | Không | Không |
| `Arrays.copyOf(array, len)` | Có, một cấp | Không | Không |
| `new ArrayList<>(source)` | Có | Không | Không |
| `List.copyOf(source)` | Snapshot container, có thể tái sử dụng list bất biến | Có | Không |
| `Collections.unmodifiableList(source)` | **Không**; chỉ tạo view | Có, qua view | Không |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Có qua bản `ArrayList` mới | Có, qua view | Không |
| `Map.copyOf(source)` | Snapshot ánh xạ, có thể tái sử dụng map bất biến | Có | Không |
| `record` | Sinh trường final, constructor và accessor | Không tự chặn sửa đối tượng thành phần | Không |
| `Collections.unmodifiableMap(new LinkedHashMap<>(source))` | Có ở cấp map | Có, qua view | Không |

Đừng nhầm “không sửa được qua tham chiếu này” với “không thể bị thay đổi từ nơi khác”. Một unmodifiable view có thể phản ánh thay đổi của nguồn. Một record có `List<MutableLine>` vẫn có phần tử thay đổi được. Một mảng được sao chép lúc nhận vào vẫn có thể bị sửa nếu getter trả thẳng mảng bên trong.

### 10.1. `Date`, `ByteBuffer` và các kiểu thư viện khác

Một số kiểu Java không trông giống collection nhưng cũng chứa trạng thái mutable:

```java
import java.util.Date;

final class EventTime {
    private final Date at;

    EventTime(Date at) {
        this.at = new Date(at.getTime());
    }

    Date at() {
        return new Date(at.getTime());
    }
}
```

`Date` có setter và là kiểu mutable, nên sao chép ở cả hai phía nếu vẫn dùng nó. Trong ứng dụng mới, `Instant` hoặc các kiểu `java.time` bất biến thường dễ suy luận hơn và giảm nhu cầu sao chép.

Tương tự, `ByteBuffer.asReadOnlyBuffer()` chỉ cung cấp một view không sửa được **qua view đó**; nếu dữ liệu phía sau còn bị sửa từ nơi khác, view có thể phản ánh thay đổi. Khi cần snapshot byte độc lập, hãy sao chép nội dung theo hợp đồng buffer và giới hạn `position/limit`.

### 10.2. Chọn mức bảo vệ theo ranh giới

Không phải lúc nào cũng hợp lý tạo bản sao ở mọi lời gọi. Ví dụ một record chỉ chứa `String` và `long` không cần clone, vì chúng không rò rỉ trạng thái mutable. Với một list rất lớn nhưng chỉ được dùng nội bộ và đã có ownership rõ ràng, việc sao chép nhiều lần có thể lãng phí.

Điều quan trọng là **giao kèo sở hữu dữ liệu**: ai được sửa, ai chỉ được đọc, dữ liệu có còn được sử dụng ngoài lớp này không, và liệu các tầng khác có thể giữ tham chiếu hay không. Khi giao kèo không được kiểm soát hoặc dữ liệu đi qua API công khai, defensive copying thường là cách bảo vệ dễ hiểu và đáng tin cậy.

## 11. Đánh đổi hiệu năng và bộ nhớ

Phòng vệ tham chiếu cần chi phí:

- Sao chép mảng `n` phần tử thông thường cần **O(n)** thời gian và bộ nhớ bổ sung O(n).
- Sao chép danh sách `n` phần tử cũng cần duyệt/copy container; nếu sao chép từng phần tử mutable, chi phí tăng theo tổng dữ liệu của các phần tử.
- Sao chép nhiều cấp có thể tốn đáng kể bộ nhớ nếu có các collection lớn hoặc đồ thị đối tượng phức tạp.
- Trả `byte[].clone()` trên **mỗi lần gọi getter** tạo một mảng mới; điều này đúng về phòng vệ nhưng không miễn phí.

Tuy nhiên, bỏ sao chép để tối ưu sớm có thể khiến dữ liệu bị sửa ngoài ý muốn, gây lỗi khó kiểm tra và chi phí sửa sai cao hơn. Hướng xử lý là **đặt bản sao ở đúng ranh giới**:

- Chuyển DTO mutable thành mô hình bất biến ngay khi đi vào lõi xử lý.
- Chỉ sao chép cấp mutable, không sao chép lại các giá trị bất biến.
- Tránh getter trả mảng lớn liên tục; cân nhắc cung cấp thao tác đọc có kiểm soát, checksum, độ dài hoặc API chuyên biệt khi phù hợp.
- Với các thuật toán biến đổi dữ liệu lớn, cân nhắc cấu trúc dữ liệu bất biến có chia sẻ cấu trúc (*persistent data structures*) thay vì tạo bản sao toàn bộ nhiều lần.
- Đo đạc hiệu năng thực tế trước khi bỏ đi các ranh giới bảo vệ cần thiết.

Sao chép phòng vệ còn liên quan đến **đồng thời**: một copy thực hiện trên dữ liệu đang bị sửa có thể nhận trạng thái không nhất quán. Nếu cần snapshot nhất quán giữa nhiều trường, phải phối hợp ở mức nguồn dữ liệu (khóa, transaction, phiên bản dữ liệu, snapshot API hoặc chiến lược tương đương). Không nên gán cho `List.copyOf` một bảo đảm nguyên tử mà API đó không cung cấp.

## 12. Một số lỗi thiết kế phổ biến

**Chỉ dùng `final`.** `final List<String>` ngăn gán lại biến, không ngăn thay đổi nội dung `ArrayList`.

**Chỉ dùng `record`.** Record có trường `byte[]` và accessor mặc định vẫn làm rò rỉ mảng. Cần constructor/accessor phòng vệ khi thành phần mutable.

**Tin rằng `List.copyOf` là deep copy.** Nó giữ các tham chiếu phần tử. Nếu phần tử là `MutableLine`, danh sách vẫn quan sát thay đổi trong `MutableLine`.

**Dùng `Collections.unmodifiableList(source)` với nguồn do bên ngoài nắm giữ.** View không cho sửa trực tiếp, nhưng nguồn vẫn đổi được và view thay đổi theo.

**Sao chép constructor nhưng quên getter.** Getter trả thẳng `byte[]` cho phép sửa dữ liệu từ bên ngoài.

**Sao chép getter nhưng quên constructor.** Đầu vào còn bị giữ bởi bên gọi, nên người gọi có thể sửa trạng thái lớp ngay sau khi xây dựng.

**Chỉ copy mảng ngoài của mảng nhiều chiều.** `int[][]` vẫn chia sẻ các `int[]` bên trong khi dùng `clone()` một cấp.

**Dùng `clone()` cho mọi đối tượng mà không xem hợp đồng.** `Object.clone()` và nhiều cơ chế clone mặc định chỉ sao chép nông; một số lớp không hỗ trợ clone, có tài nguyên không thể/không nên nhân bản hoặc có cấu trúc tham chiếu đặc biệt.

**Dùng serialization làm deep copy mặc định.** Không phải mọi đối tượng đều serialize được; chi phí có thể cao, có vấn đề về phiên bản và an toàn. Nên mô hình hóa dữ liệu cần giữ hơn là kỳ vọng một “deepClone” tự động giải quyết mọi trường hợp.

**Bỏ qua `null`.** `List.copyOf`, `Map.copyOf` và các constructor minh họa có thể từ chối null. Nếu nghiệp vụ cần biểu diễn vắng mặt, dùng một hợp đồng rõ ràng (ví dụ `Optional` ở ranh giới thích hợp) thay vì âm thầm dựa vào một giá trị null không được kiểm soát.

**Nhầm bất biến với bảo mật.** Sao chép mảng chứa dữ liệu bí mật có thể làm tăng số bản lưu trong bộ nhớ. Cần cân nhắc vòng đời dữ liệu, quyền truy cập, cơ chế xóa thích hợp và các ràng buộc của môi trường; bất biến không tự bảo đảm an toàn thông tin.

## 13. Bài tập vận dụng

### Bài 1 — Tìm đường rò rỉ tham chiếu

Cho lớp:

```java
final class Draft {
    private final byte[] bytes;
    private final List<StringBuilder> titles;

    Draft(byte[] bytes, List<StringBuilder> titles) {
        this.bytes = bytes.clone();
        this.titles = List.copyOf(titles);
    }

    byte[] bytes() {
        return bytes;
    }

    List<StringBuilder> titles() {
        return titles;
    }
}
```

Hãy liệt kê **ít nhất hai** cách để bên gọi làm thay đổi dữ liệu quan sát được qua một `Draft` sau khi xây dựng. Sửa lớp sao cho các trường giữ được snapshot độc lập.

**Gợi ý đáp án:** getter `bytes()` trả mảng bên trong nên có thể bị sửa trực tiếp; `titles` chứa `StringBuilder` mutable nên có thể bị sửa qua tham chiếu phần tử từ đầu vào hoặc qua getter. Cần trả `bytes.clone()` và biến đổi các `StringBuilder` sang `String` bất biến trước khi giữ (điều này làm thay đổi hợp đồng kiểu danh sách).

### Bài 2 — View hay snapshot?

```java
List<String> origin = new ArrayList<>(List.of("A"));
List<String> a = Collections.unmodifiableList(origin);
List<String> b = List.copyOf(origin);

origin.add("B");
```

Dự đoán nội dung `a` và `b`. **Đáp án:** `a` là `[A, B]` do phản ánh nguồn; `b` là `[A]` vì giữ snapshot container lúc gọi `copyOf`.

### Bài 3 — Mảng nhiều chiều

Tạo `int[][] grid` gồm hai hàng. So sánh `grid.clone()` với `Arrays.stream(grid).map(int[]::clone).toArray(int[][]::new)`. Hãy sửa một phần tử của `grid` rồi giải thích vì sao hai bản sao quan sát khác nhau.

### Bài 4 — Record có phần tử mutable

Định nghĩa `record Basket(List<MutableLine> lines)` và tạo một bản thể từ danh sách đầu vào. Hãy giải thích vì sao `lines = List.copyOf(lines)` trong compact constructor vẫn chưa đủ để bất biến sâu. Chuyển `MutableLine` thành `LineSnapshot` và chọn accessor phù hợp để giữ bất biến.

### Bài 5 — Map có danh sách lồng nhau

Cho `Map<String, List<String>> labels` có các danh sách value là `ArrayList`. Viết hàm thuần `freezeLabels` trả một `Map<String, List<String>>` không sửa được, sao chép từng danh sách value. Kiểm tra hai hướng: sửa map/list đầu vào và thử sửa map/list đầu ra. Nếu phải giữ thứ tự khóa theo đầu vào, nên sử dụng cấu trúc gì?

**Gợi ý:**

```java
static Map<String, List<String>> freezeLabels(
        Map<String, List<String>> input
) {
    Map<String, List<String>> copy = new LinkedHashMap<>();
    input.forEach((key, values) ->
            copy.put(key, List.copyOf(values))
    );
    return Collections.unmodifiableMap(copy);
}
```

Hàm trên giả định key và các value hợp lệ, không null; chỉ làm việc đúng khi các phần tử String là bất biến. Nếu đầu vào có thể bị sửa đồng thời trong lúc duyệt, cần một cơ chế snapshot nhất quán bên ngoài hàm.

### Bài 6 — Chọn ranh giới và đánh đổi

Một dịch vụ nhận đối tượng chứa một mảng byte 10 MB và thực hiện 20 bước phân tích thuần. Bạn có nên `clone()` mảng trước **mỗi bước** không? Hãy đề xuất một ranh giới phòng vệ đủ tin cậy, xét quyền sở hữu dữ liệu, việc công bố getter, bộ nhớ và khả năng dữ liệu bị sửa bởi luồng khác.

**Câu hỏi tự kiểm tra:** `List.copyOf(list)` đã bảo đảm dữ liệu bất biến hoàn toàn chưa? **Chưa.** Nó ngăn sửa danh sách qua API trả về và tạo snapshot của các tham chiếu phần tử, nhưng không làm bất biến những đối tượng mutable nằm trong danh sách.

## 14. Kết luận

Sao chép phòng vệ là cách **kiểm soát quyền sở hữu trạng thái** ở những nơi dữ liệu Java có thể chia sẻ tham chiếu. Với mảng, thường phải sao chép khi nhận và khi trả. Với danh sách, `List.copyOf` tạo snapshot của container nhưng không bảo vệ các phần tử mutable. Với cấu trúc lồng nhau, phải quyết định cấp nào cần sao chép và cấp nào có thể chia sẻ an toàn vì đã bất biến.

Khi mô hình bên trong dùng các giá trị bất biến, pipeline hàm thuần và hàm bậc cao sẽ dễ hiểu hơn: kết quả không còn bị thay đổi âm thầm qua một alias bên ngoài. Tuy nhiên, bản sao không tự giải quyết đồng bộ nhiều luồng, giao dịch, hiệu năng hay bảo mật. Thiết kế tốt là **sao chép đúng cấp, đúng ranh giới, theo hợp đồng nghiệp vụ**, thay vì áp dụng clone máy móc cho mọi đối tượng.
