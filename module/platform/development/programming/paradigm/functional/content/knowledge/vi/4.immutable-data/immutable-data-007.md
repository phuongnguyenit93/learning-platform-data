# Tạo phiên bản dữ liệu mới thay vì sửa dữ liệu cũ

Khi xử lý một giỏ hàng, ta thường bắt đầu với trạng thái “hai cuốn sách” rồi cập nhật thành “ba cuốn sách”. Cách quen thuộc trong lập trình hướng đối tượng là gọi setter hoặc thay đổi một `Map` đang được dùng chung. Trong **lập trình hàm**, ta có thể chọn một hợp đồng khác: **mỗi thay đổi tạo ra một giá trị trạng thái mới, còn trạng thái trước đó vẫn giữ nguyên**.

Ví dụ, từ giỏ `v1` chứa hai cuốn sách, thao tác tăng số lượng có thể trả về `v2` chứa ba cuốn. Cả hai phiên bản tồn tại như hai giá trị độc lập. Người đọc có thể tính tổng tiền của `v1` ngay cả sau khi `v2` được tạo, so sánh sự khác nhau giữa chúng, hoặc dùng `v1` để tái hiện lỗi. Điều này mang lại lợi ích về **suy luận**, **kiểm thử**, **undo/redo**, **chụp snapshot** và **phối hợp giữa các luồng xử lý**.

Nhưng tạo phiên bản mới không chỉ là thêm số `version`, không đồng nghĩa sao chép toàn bộ đồ thị đối tượng mỗi lần, và cũng **không tự giải quyết các xung đột cập nhật đồng thời**. Bài này nằm trong chương **Dữ liệu bất biến** của module **`FUNCTIONAL_PROGRAMMING`**. Chúng ta sẽ đi từ mô hình giá trị, những bẫy tham chiếu có thể sửa, tới một chương trình Java 17 hoàn chỉnh và các lựa chọn hiệu năng có cân nhắc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **immutable state update**: một hàm nhận trạng thái cũ, trả trạng thái mới và không sửa trạng thái đã được cung cấp.
- Phân biệt **giá trị cũ**, **snapshot**, **read-only view**, **shallow copy**, **deep copy**, **copy-on-write** và **persistent data structure**.
- Dùng `record`, `List.copyOf`, `Map.copyOf`, các kiểu giá trị bất biến và constructor phòng vệ đúng mức trong Java 17.
- Viết các thao tác **thêm, cập nhật, xóa** giỏ hàng theo mẫu `Cart → Cart` mà không tạo tác dụng phụ trên đối tượng cũ.
- Hiểu **structural sharing** và vì sao các giá trị con bất biến có thể được chia sẻ an toàn giữa nhiều phiên bản.
- Phân tích chi phí cập nhật, giữ lịch sử và thu gom các phiên bản không còn được tham chiếu.
- Phân biệt tạo phiên bản bất biến với **versioning của database**, **event sourcing** và **cơ chế kiểm soát xung đột**.
- Tổ chức cập nhật đồng thời bằng một điểm sở hữu trạng thái, ví dụ `AtomicReference.updateAndGet`, và hiểu tại sao updater phải không có hiệu ứng bên ngoài.
- Viết kiểm thử để bảo đảm phiên bản cũ không đổi, dữ liệu mới đúng, đầu vào không bị sửa và các bất biến được bảo vệ.

## 2. “Sửa” và “tạo phiên bản mới” là hai hợp đồng khác nhau

### 2.1. Cập nhật trực tiếp đối tượng đang được chia sẻ

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> cart = new HashMap<>();
cart.put("BOOK", 2);

Map<String, Integer> anotherReference = cart;

cart.put("BOOK", 3);

System.out.println(cart.get("BOOK"));             // 3
System.out.println(anotherReference.get("BOOK")); // 3
```

Hai biến cùng tham chiếu một `HashMap`. Khi một biến sửa map, biến kia quan sát được thay đổi. Nếu một hàm nhận `cart` với kỳ vọng “tính tiền theo dữ liệu ban đầu”, giá trị có thể thay đổi trước khi hàm kết thúc nếu các thành phần khác còn nắm quyền sửa cùng object.

### 2.2. Tạo một giá trị trạng thái mới

```java
Map<String, Integer> version1 = Map.of("BOOK", 2);

Map<String, Integer> editable = new HashMap<>(version1);
editable.put("BOOK", 3);

Map<String, Integer> version2 = Map.copyOf(editable);

System.out.println(version1.get("BOOK")); // 2
System.out.println(version2.get("BOOK")); // 3
```

Ở đây:

- `version1` là map không cho sửa.
- Ta tạo một map tạm riêng cho thao tác cập nhật.
- `version2` là kết quả không cho sửa ở cấp container.
- `version1` không bị tác động.

Điểm quan trọng không nằm ở việc có dùng `HashMap` tạm hay không. Điều quan trọng là **mutation tạm bị đóng kín trong phép tính**, không ai bên ngoài có tham chiếu tới map tạm ấy, và hàm trả một **giá trị đã hoàn thiện**.

### 2.3. Cách đọc theo kiểu hàm thuần

Mẫu tổng quát:

\[
\operatorname{update}: S \times C \rightarrow S
\]

Trong đó:

- `S` là kiểu trạng thái.
- `C` là lệnh hoặc thông tin thay đổi.
- Giá trị trả về là một `S` mới, còn `S` cũ không thay đổi.

Ví dụ:

```text
update(cartV1, SetQuantity("BOOK", 3)) = cartV2

cartV1["BOOK"] = 2  // vẫn đúng sau khi tạo cartV2
cartV2["BOOK"] = 3
```

Khi thao tác tuân theo hợp đồng giá trị, ta có thể đánh giá nó độc lập với thời điểm ghi database hoặc thời điểm nhận request. **State transition** là phép tính; việc **công bố hoặc lưu trạng thái mới** là một trách nhiệm khác.

## 3. Sơ đồ luồng phiên bản

```mermaid
flowchart TD
    A["Cart v0: rỗng"] -->|"add BOOK x2"| B["Cart v1: BOOK x2"]
    B -->|"add PEN x1"| C["Cart v2: BOOK x2, PEN x1"]
    C -->|"set BOOK x3"| D["Cart v3: BOOK x3, PEN x1"]
    D -->|"remove PEN"| E["Cart v4: BOOK x3"]
    C -. "v2 vẫn có thể đọc" .-> F["Báo cáo / kiểm thử từ snapshot v2"]
    B -. "v1 vẫn có thể đọc" .-> G["Undo / so sánh giá trị"]
```

Sơ đồ không hàm ý mọi ứng dụng phải giữ tất cả phiên bản trong bộ nhớ. Nó chỉ nói rằng **một phiên bản còn được tham chiếu sẽ không bị thao tác tạo phiên bản mới sửa đổi**.

Nếu ứng dụng chỉ giữ `cartV4` và không còn tham chiếu tới các phiên bản trước, các đối tượng không còn dùng tới có thể được garbage collector thu hồi khi đủ điều kiện.

## 4. Bất biến ở cấp nào?

Từ “immutable” thường bị dùng cho nhiều thuộc tính khác nhau:

| Khái niệm | Có nghĩa gì? | Ví dụ Java 17 |
| --- | --- | --- |
| **Biến không được gán lại** | Tham chiếu local/field không bị gán object khác | `final List<String> names` |
| **Read-only wrapper** | Không sửa được qua wrapper nhưng nguồn gốc có thể đổi | `Collections.unmodifiableList(source)` |
| **Snapshot ở cấp container** | Danh sách/map không đổi theo thay đổi cấu trúc của nguồn sau khi sao chép | `List.copyOf(source)` |
| **Bất biến sâu theo mô hình giá trị** | Các phần tử và những thành phần lồng nhau cũng không thay đổi qua alias | `List<String>` với phần tử `String` bất biến |
| **Persistent data structure** | Cập nhật tạo cấu trúc mới, phiên bản cũ vẫn dùng được; thường chia sẻ node bất biến | Vector/tree/trie persistent |
| **Version history** | Ứng dụng lưu nhiều giá trị trạng thái qua thời gian | `List<Cart> history` |
| **Database version number** | Metadata hỗ trợ đồng bộ, kiểm tra thay đổi hoặc concurrency | Cột `version`, optimistic locking |

**Không được đánh đồng** một trong các mục ở trên với tất cả mục còn lại. Đặc biệt, `final` không làm một `ArrayList` bất biến, và một record chứa `byte[]` vẫn có thể bị sửa gián tiếp.

## 5. Bẫy thứ nhất: read-only view không phải snapshot

Một ví dụ quan trọng:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("BOOK");

List<String> view =
        Collections.unmodifiableList(source);

List<String> snapshot =
        List.copyOf(source);

source.add("PEN");

System.out.println(view);     // [BOOK, PEN]
System.out.println(snapshot); // [BOOK]
```

`view.add(...)` ném `UnsupportedOperationException`, nhưng **view vẫn phản ánh thay đổi ở `source`**. `snapshot` được tạo từ nội dung nguồn vào lúc copy và không tăng thêm phần tử chỉ vì sau đó nguồn bị sửa.

Nếu một method “tạo phiên bản mới” chỉ trả `Collections.unmodifiableList(source)` mà không sao chép một nguồn mutable, nó có thể **không bảo toàn phiên bản cũ** như đã hứa.

### 5.1. Không dùng `==` để kiểm tra đã tạo snapshot hay chưa

`List.copyOf` có thể tái sử dụng một danh sách đã là unmodifiable thay vì cấp phát object mới. Vì vậy, đừng viết test:

```java
assertNotSame(source, snapshot);
```

rồi xem đó là tiêu chí chính của tính bất biến. Điều cần chứng minh là **giá trị quan sát không đổi sau khi caller sửa nguồn mutable**, cùng với việc wrapper không cho sửa.

### 5.2. Map.copyOf không cam kết thứ tự duyệt

`Map.copyOf` tạo map không cho sửa và từ chối khóa/giá trị `null`. Nhưng **thứ tự iteration không được bảo đảm theo thứ tự insertion**. Nếu báo cáo cần thứ tự SKU tăng dần, một lựa chọn có chủ đích:

```java
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

static Map<String, Long> sortedSnapshot(
        Map<String, Long> source
) {
    return Collections.unmodifiableMap(
            new TreeMap<>(source)
    );
}
```

Wrapper ở đây nằm trên một `TreeMap` **mới được tạo và không bị lộ cho caller**, vì vậy nó tạo snapshot cấu trúc và giữ thứ tự khóa. Đừng trả cùng `TreeMap` mutable cho người khác rồi trông chờ `unmodifiableMap` cô lập những thay đổi phía ngoài.

## 6. Bẫy thứ hai: bản sao nông và phần tử mutable

`List.copyOf` là phòng vệ ở **cấp danh sách**, không tự nhân bản sâu từng phần tử.

```java
import java.util.ArrayList;
import java.util.List;

final class MutableAddress {
    String city;

    MutableAddress(String city) {
        this.city = city;
    }
}

MutableAddress address = new MutableAddress("Hanoi");

List<MutableAddress> snapshot =
        List.copyOf(List.of(address));

address.city = "Da Nang";

System.out.println(snapshot.get(0).city); // Da Nang
```

Cấu trúc danh sách không đổi, nhưng **đối tượng bên trong đổi**. Nếu chính sách nghiệp vụ dựa vào thành phố, snapshot ấy không phải một giá trị bất biến sâu.

### 6.1. Chọn phần tử bất biến

Nếu miền dữ liệu cho phép, thiết kế:

```java
record Address(String city) {
    Address {
        java.util.Objects.requireNonNull(city, "city");
    }
}
```

Một bản ghi `Address` có `String` bất biến là mô hình giá trị ổn định hơn. Khi muốn đổi thành phố, tạo `new Address("Da Nang")` thay vì đổi field của object cũ.

### 6.2. Bản ghi chứa mảng cần sao chép hai chiều

`record` không tự phòng vệ mảng:

```java
record UnsafeBlob(byte[] bytes) {}

byte[] source = {1, 2, 3};
UnsafeBlob blob = new UnsafeBlob(source);

source[0] = 9;
System.out.println(blob.bytes()[0]); // 9
```

Một implementation tốt hơn nếu muốn tránh alias mutable:

```java
import java.util.Objects;

record Blob(byte[] bytes) {
    Blob {
        Objects.requireNonNull(bytes, "bytes");
        bytes = bytes.clone(); // Sao chép đầu vào.
    }

    @Override
    public byte[] bytes() {
        return bytes.clone(); // Không để lộ mảng nội bộ.
    }
}
```

**Lưu ý:** `record.equals` sinh tự động so sánh array theo tham chiếu, không tự dùng `Arrays.equals` cho nội dung. Nếu muốn `Blob` có ngữ nghĩa bằng nhau theo bytes, phải tự thiết kế `equals`/`hashCode` cho nội dung, hoặc dùng một kiểu giá trị phù hợp. Phòng vệ mảng và ngữ nghĩa so sánh là **hai vấn đề khác nhau**.

### 6.3. Không tạo bản sao “bất biến” khi nguồn đang bị sửa đồng thời

`List.copyOf(source)` **không phải snapshot nguyên tử** của một `ArrayList` mà thread khác đang thay đổi trong lúc sao chép. Cần quản lý ownership, đồng bộ hoặc chụp snapshot từ một nguồn có hợp đồng nhất quán trước khi đưa vào lõi.

Việc dùng kiểu bất biến **giảm rủi ro chia sẻ trạng thái sau khi xây dựng**, chứ không xóa tất cả yêu cầu đồng bộ ở ranh giới tạo đối tượng.

## 7. Thiết kế API theo lối “with” thay cho setter

Một đối tượng mutable thường được cập nhật:

```java
profile.setDisplayName("Linh");
profile.setLocale("vi");
```

Nếu `profile` đang được dùng ở nhiều nơi, mỗi setter đổi trạng thái mà các bên cùng quan sát.

Một kiểu giá trị trả bản mới:

```java
import java.util.Locale;
import java.util.Objects;

record Profile(String displayName, Locale locale) {
    Profile {
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(locale, "locale");

        if (displayName.isBlank()) {
            throw new IllegalArgumentException("Blank display name");
        }
    }

    Profile withDisplayName(String newName) {
        return new Profile(newName, locale);
    }

    Profile withLocale(Locale newLocale) {
        return new Profile(displayName, newLocale);
    }
}
```

Sử dụng:

```java
Profile before =
        new Profile("Minh", Locale.ENGLISH);

Profile after =
        before.withDisplayName("Linh")
              .withLocale(Locale.forLanguageTag("vi"));

System.out.println(before.displayName()); // Minh
System.out.println(after.displayName());  // Linh
```

Hàm `withDisplayName` không sửa `before`. Nó dựng một record mới với giá trị thay đổi, còn các trường khác được giữ lại theo ngữ nghĩa.

### 7.1. “Wither” không nhất thiết phải trả đối tượng mới khi không đổi

Một implementation có thể kiểm tra:

```java
Profile withDisplayName(String newName) {
    if (displayName.equals(newName)) {
        return this;
    }
    return new Profile(newName, locale);
}
```

Nếu đối tượng bất biến và hợp đồng công bố theo **giá trị**, việc trả chính `this` khi không có thay đổi là hợp lý. Không nên yêu cầu mọi lần gọi `with...` phải có object identity mới.

### 7.2. Hàm đổi trạng thái không nhất thiết đặt trong record

Có hai kiểu API:

```java
Profile updated = profile.withDisplayName("Linh");
```

hoặc:

```java
Profile updated = renameProfile(profile, "Linh");
```

Cả hai đều có thể thuần. Chọn method trên value object khi thay đổi gắn chặt với invariant của chính kiểu; chọn hàm domain độc lập khi thao tác kết hợp nhiều đối tượng hoặc chính sách bên ngoài.

**Lập trình hàm không bắt buộc mọi phép biến đổi đều là static method.** Điều cần giữ là đầu vào/đầu ra và tác dụng phụ rõ ràng.

## 8. Các phiên bản không nhất thiết là một chuỗi tuyến tính

Từ một giá trị `v1`, ta có thể tạo hai nhánh:

```java
Profile v1 = new Profile("Minh", Locale.ENGLISH);

Profile nameChanged =
        v1.withDisplayName("Linh");

Profile localeChanged =
        v1.withLocale(Locale.FRENCH);
```

`nameChanged` và `localeChanged` đều bắt nguồn từ `v1`, không nhất thiết cái nào “xảy ra trước” theo nghĩa nghiệp vụ.

```mermaid
flowchart TD
    V1["v1: Minh, en"] --> A["Nhánh A: Linh, en"]
    V1 --> B["Nhánh B: Minh, fr"]
    A -. "Cần chính sách merge" .-> C["Linh, fr ?"]
    B -. "Cần chính sách merge" .-> C
```

Sự độc lập này giúp:

- Tạo bản nháp từ cùng một phiên bản cơ sở.
- Thử hai phương án cấu hình.
- Giữ snapshot để undo hoặc so sánh.
- Xử lý nhiều phép tính đọc cùng dữ liệu mà không bị writer đổi dữ liệu phía dưới.

Nhưng **ghép hai nhánh không tự động an toàn**. Nếu cả hai sửa cùng một thuộc tính, hệ thống phải có **quy tắc giải quyết xung đột**. Dữ liệu bất biến bảo đảm bản cũ không bị sửa; nó không quyết định thay đổi nào được quyền thắng.

## 9. Ví dụ nghiệp vụ: quản lý phiên bản giỏ hàng

Chúng ta xây giỏ hàng có:

- `CartLine`: SKU, đơn giá VND và số lượng.
- `Cart`: số `revision` và map SKU → `CartLine`.
- Các thao tác thuần: `addLine`, `setQuantity`, `removeLine`.
- Hàm đọc thuần: `totalVnd`.
- Điều kiện mỗi SKU xuất hiện tối đa một lần.
- Bất biến: SKU không rỗng, đơn giá không âm, số lượng dương, version không âm.
- Không cho caller sửa map đã được trả về.

Tổng tiền:

\[
\operatorname{totalVnd}(cart)=
\sum_{line\in cart.lines} line.unitPriceVnd\times line.quantity
\]

Chúng ta dùng `long` và phép toán `Exact` để không chấp nhận overflow âm thầm. Đây là mô hình **doanh thu/giá trị số nguyên VND minh họa**, chưa bao gồm thuế, giảm giá, tồn kho hay xác minh đơn giá từ catalog có thẩm quyền.

### 9.1. Hợp đồng tạo phiên bản

| Thao tác | Khi thành công | Khi đầu vào sai |
| --- | --- | --- |
| `addLine(cart, line)` | Trả giỏ mới, revision tăng 1 | Từ chối SKU trùng |
| `setQuantity(cart, sku, quantity)` | Trả giỏ mới, revision tăng 1 nếu có thay đổi | Từ chối SKU thiếu/số lượng không dương |
| `setQuantity` với cùng số lượng | Trả giỏ cũ, revision giữ nguyên | Không phải một thay đổi thực tế |
| `removeLine(cart, sku)` | Trả giỏ mới, revision tăng 1 | Từ chối SKU thiếu |
| `totalVnd(cart)` | Trả tổng tiền theo giá trị | Ném lỗi số học nếu vượt `long` |

**Revision tăng theo thao tác thay đổi trong ví dụ**, không có nghĩa đã ghi xuống database. Bản thân `Cart` không lưu toàn bộ lịch sử; muốn xem lại phiên bản cũ phải **giữ tham chiếu hoặc lưu snapshot** ở nơi khác.

## 10. Java 17 chạy độc lập: giỏ hàng nhiều phiên bản

Lưu toàn bộ chương trình dưới đây vào `ImmutableCartVersionsDemo.java`. Các class/record được định nghĩa lồng bên trong để dễ biên dịch và chạy ví dụ.

```java
import java.util.Collections;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public final class ImmutableCartVersionsDemo {

    private ImmutableCartVersionsDemo() {}

    // 1. Một dòng hàng bất biến theo ngữ nghĩa giá trị.
    public record CartLine(
            String sku,
            long unitPriceVnd,
            int quantity
    ) {
        public CartLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    unitPriceVnd < 0L ||
                    quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid cart line"
                );
            }
        }

        public long amountVnd() {
            return Math.multiplyExact(
                    unitPriceVnd,
                    (long) quantity
            );
        }

        public CartLine withQuantity(int nextQuantity) {
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                        "Quantity must be positive"
                );
            }

            if (quantity == nextQuantity) {
                return this;
            }

            return new CartLine(
                    sku,
                    unitPriceVnd,
                    nextQuantity
            );
        }
    }

    // 2. Cart chụp map snapshot; không lộ TreeMap mutable.
    public record Cart(
            long revision,
            Map<String, CartLine> lines
    ) {
        public Cart {
            if (revision < 0L) {
                throw new IllegalArgumentException(
                        "Negative revision"
                );
            }

            Objects.requireNonNull(lines, "lines");
            TreeMap<String, CartLine> copy =
                    new TreeMap<>();

            for (var entry : lines.entrySet()) {
                String sku = Objects.requireNonNull(
                        entry.getKey(), "sku key"
                );

                CartLine line = Objects.requireNonNull(
                        entry.getValue(), "cart line"
                );

                if (!sku.equals(line.sku())) {
                    throw new IllegalArgumentException(
                            "Map key differs from line SKU"
                    );
                }

                copy.put(sku, line);
            }

            lines = Collections.unmodifiableMap(copy);
        }

        public static Cart empty() {
            return new Cart(0L, Map.of());
        }

        public long totalVnd() {
            long total = 0L;

            for (CartLine line : lines.values()) {
                total = Math.addExact(
                        total,
                        line.amountVnd()
                );
            }

            return total;
        }
    }

    // 3. Mỗi operation tính một trạng thái mới từ trạng thái cũ.
    public static Cart addLine(
            Cart current,
            CartLine added
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(added, "added");

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        CartLine existing =
                copy.putIfAbsent(added.sku(), added);

        if (existing != null) {
            throw new IllegalArgumentException(
                    "SKU already exists: " + added.sku()
            );
        }

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    public static Cart setQuantity(
            Cart current,
            String sku,
            int newQuantity
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(sku, "sku");

        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive"
            );
        }

        CartLine existing = current.lines().get(sku);

        if (existing == null) {
            throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
            );
        }

        if (existing.quantity() == newQuantity) {
            // Không có thay đổi: giữ cả giá trị và revision.
            return current;
        }

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        copy.put(sku, existing.withQuantity(newQuantity));

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    public static Cart removeLine(
            Cart current,
            String sku
    ) {
        Objects.requireNonNull(current, "current");
        Objects.requireNonNull(sku, "sku");

        if (!current.lines().containsKey(sku)) {
            throw new IllegalArgumentException(
                    "Unknown SKU: " + sku
            );
        }

        Map<String, CartLine> copy =
                new TreeMap<>(current.lines());

        copy.remove(sku);

        return new Cart(
                Math.addExact(current.revision(), 1L),
                copy
        );
    }

    // 4. Application shell minh họa nhiều phiên bản.
    public static void main(String[] args) {
        Cart v0 = Cart.empty();

        Cart v1 = addLine(
                v0,
                new CartLine("BOOK", 100_000L, 2)
        );

        Cart v2 = addLine(
                v1,
                new CartLine("PEN", 40_000L, 1)
        );

        Cart v3 = setQuantity(v2, "BOOK", 3);
        Cart v4 = removeLine(v3, "PEN");

        System.out.println(v0.totalVnd()); // 0
        System.out.println(v1.totalVnd()); // 200000
        System.out.println(v2.totalVnd()); // 240000
        System.out.println(v3.totalVnd()); // 340000
        System.out.println(v4.totalVnd()); // 300000

        System.out.println(v1.lines().get("BOOK").quantity());
        // 2 -- v1 không bị đổi bởi v3.

        System.out.println(v2.lines().get("BOOK").quantity());
        // 2 -- v2 không bị đổi bởi v3.

        System.out.println(v3.lines().get("BOOK").quantity());
        // 3 -- bản mới có số lượng mới.

        System.out.println(v2.revision()); // 2
        System.out.println(v3.revision()); // 3

        System.out.println(
                setQuantity(v3, "BOOK", 3) == v3
        ); // true: no-op cố ý dùng lại giá trị cũ.
    }
}
```

### 10.1. Đường dữ liệu sau mỗi lần cập nhật

| Phiên bản | Nội dung | Revision | Total VND |
| --- | --- | ---: | ---: |
| `v0` | Rỗng | 0 | 0 |
| `v1` | BOOK × 2 | 1 | 200.000 |
| `v2` | BOOK × 2, PEN × 1 | 2 | 240.000 |
| `v3` | BOOK × 3, PEN × 1 | 3 | 340.000 |
| `v4` | BOOK × 3 | 4 | 300.000 |

Kết quả của `v1` không thay đổi sau khi tạo `v2`, `v3` hoặc `v4`. Đây là **tính chất phải kiểm tra bằng test**, chứ không chỉ suy ra vì các trường record là `final`.

### 10.2. Bất biến của Cart được bảo vệ ở constructor

Constructor `Cart` không chỉ nhận map rồi giữ nguyên tham chiếu. Nó:

1. Từ chối revision âm.
2. Từ chối map, khóa hoặc dòng hàng `null`.
3. Kiểm tra khóa map khớp với `line.sku()`.
4. Sao chép dữ liệu sang `TreeMap` riêng.
5. Công bố `Collections.unmodifiableMap(copy)`.

Vì `CartLine` chỉ chứa `String` và primitive, có thể chia sẻ mỗi dòng giữa các phiên bản mà không có nguy cơ caller sửa từng field trong dòng ấy. Nếu `CartLine` về sau chứa mảng, danh sách hoặc object mutable, hợp đồng này **phải được rà soát lại**.

### 10.3. Vì sao các hàm cập nhật không phải I/O?

`addLine`, `setQuantity` và `removeLine`:

- Chỉ đọc trạng thái `current` đã được mô hình hóa.
- Chỉ tạo/cập nhật cấu trúc tạm bên trong lời gọi.
- Trả một `Cart` mới hoặc giữ nguyên `Cart` cũ cho no-op.
- Không sửa object mà caller đã giữ.
- Không gọi database, file, logger hoặc đồng hồ.

Theo ngữ nghĩa giá trị, các hàm này là **phép chuyển trạng thái thuần**. Chúng vẫn có thể ném lỗi xác định theo miền đầu vào, ví dụ SKU trùng hoặc revision vượt `long`, và vẫn có chi phí CPU/heap. Tính thuần không phải lời hứa “không bao giờ lỗi hoặc không bao giờ cấp phát”.

## 11. Không tạo ra lịch sử tự động

Khi thực hiện:

```java
Cart newer = setQuantity(older, "BOOK", 3);
```

`older` vẫn tồn tại **nếu còn ai giữ tham chiếu tới nó**. Nhưng method không tự ghi một “event” và cũng không lưu mọi phiên bản vào ổ đĩa.

Muốn có lịch sử trong bộ nhớ:

```java
List<Cart> history = List.of(v0, v1, v2, v3, v4);
```

Mỗi phần tử là một snapshot được giữ lại. Muốn undo bằng cách chọn lại `v2`:

```java
Cart selected = history.get(2);
```

Đây là **thao tác chọn một trạng thái đã lưu**, không tự sửa database hay tạo phiên bản thứ sáu. Nếu cần lịch sử audit bền vững, ta phải có chính sách lưu vào storage, transaction và quyền truy cập.

### 11.1. Undo và redo cần xác định semantics

Có ít nhất ba cách “undo”:

1. **Chọn lại snapshot cũ** để hiển thị/tính toán.
2. **Tạo một revision mới** có nội dung giống revision cũ, lưu như một thay đổi nghiệp vụ.
3. **Áp dụng một lệnh đảo** như giảm số lượng, có thể thất bại nếu trạng thái hiện tại đã đổi.

Ba cách không đồng nhất. Ví dụ hệ thống bán hàng đã ghi đơn và gửi email không thể “undo” tác dụng phụ chỉ bằng cách gán lại một biến `Cart`.

### 11.2. Snapshot khác event sourcing

**Snapshot versioning** lưu trạng thái tại các mốc. **Event sourcing** lưu các sự kiện có ý nghĩa rồi tính trạng thái từ chuỗi sự kiện theo chính sách.

```text
Snapshots:
    Cart v0 → Cart v1 → Cart v2 → Cart v3

Events:
    AddedLine(BOOK, 2)
    AddedLine(PEN, 1)
    QuantityChanged(BOOK, 3)

Replay:
    fold(initialCart, events) → currentCart
```

Hệ thống event-sourced có thể lưu snapshot để tăng tốc replay, nhưng **có nhiều đối tượng bất biến không tự biến hệ thống thành event sourcing**. Event sourcing còn yêu cầu event schema, ordering, idempotency, version migration và chính sách tác dụng phụ khi replay.

## 12. Structural sharing: giữ lại phần không đổi

Nếu `v2` có hai dòng hàng và `v3` chỉ thay số lượng BOOK, **dòng PEN không cần tạo lại**. Vì `CartLine` bất biến, cả hai map có thể cùng tham chiếu một object PEN mà không gặp rủi ro sửa giá trị.

```text
Cart v2                            Cart v3
  ├── Map v2                        ├── Map v3
  │    ├── BOOK → CartLine(2)      │    ├── BOOK → CartLine(3)
  │    └── PEN  ───────────────┐    │    └── PEN  ──────────────┐
  └── revision=2               │    └── revision=3             │
                                └────► CartLine("PEN", 1) ◄────┘
```

Hai map trong ví dụ **được copy riêng**, nhưng chúng **chia sẻ những object con bất biến**. Đây là chia sẻ giá trị ở cấp phần tử, khác với một cấu trúc persistent tree/trie chia sẻ cả **các nhánh node nội bộ**.

### 12.1. Persistent data structure là gì?

Một cấu trúc dữ liệu *persistent* hỗ trợ cập nhật thành phiên bản mới trong khi phiên bản cũ vẫn dùng được. Các cài đặt thường **chia sẻ cấu trúc nội bộ** thay vì sao chép mọi node mỗi lần.

Một cây tìm kiếm bất biến, chẳng hạn, có thể chỉ tạo lại những node trên đường từ gốc tới vị trí thay đổi và giữ nguyên các nhánh còn lại:

```mermaid
flowchart LR
    A["Root v1"] --> B["Nhánh trái bất biến"]
    A --> C["Nhánh phải cũ"]
    D["Root v2"] --> B
    D --> E["Nhánh phải mới"]
```

Với cây cân bằng có thiết kế phù hợp, đường cần sao chép có thể có độ dài `O(log n)`. Nhưng **không được suy rộng “persistent collection luôn cập nhật O(log n)”**: vector, trie, HAMT, danh sách liên kết và cây có các hợp đồng thời gian/bộ nhớ khác nhau.

### 12.2. “Persistent” không nhất thiết lưu trên đĩa

Trong *persistent data structures*, “persistent” nói về **khả năng giữ các phiên bản cũ sau cập nhật**, không có nghĩa dữ liệu đã được persist vào database.

Một vector persistent hoàn toàn có thể sống chỉ trong RAM. Nếu tiến trình dừng mà không lưu, dữ liệu vẫn mất.

### 12.3. Đánh đổi của demo Java 17

Demo dùng:

```java
new TreeMap<>(current.lines())
```

và constructor `Cart` lại sao chép để bảo vệ ownership. Với `n` dòng hàng, một cập nhật cần bản sao map có kích thước `O(n)`, và thời gian xây map bằng phép thêm khóa có thể tới `O(n log n)` trong trường hợp tổng quát, ngoài chi phí của constructor.

Đây là lựa chọn **ưu tiên minh bạch, dễ học và bảo vệ bất biến**. Nếu có hàng trăm nghìn dòng và hàng nghìn phiên bản, nên đo và cân nhắc persistent collection chuyên dụng hoặc mô hình dữ liệu khác.

Không được gọi demo này là một persistent `TreeMap` tối ưu chia sẻ node: nó là **copy-on-write ở cấp map**, không chia sẻ nhánh nội bộ.

## 13. Chi phí bộ nhớ khi giữ nhiều phiên bản

Giả sử một giỏ có `n` dòng và ứng dụng giữ `k` phiên bản sau các thay đổi.

- Với cách **copy nguyên map** mỗi lần, các map có thể cần `O(k·n)` tham chiếu/entry trong trường hợp đơn giản, chưa kể các đối tượng dòng mới.
- Nếu chỉ giữ **phiên bản mới nhất**, nhiều map cũ có thể được GC khi không còn tham chiếu.
- Với cấu trúc persistent có structural sharing, tổng số node mới có thể thấp hơn đáng kể cho các cập nhật nhỏ, nhưng phụ thuộc cấu trúc và workload.
- Các bản sao bất biến giúp giải thích rõ **ai sở hữu dữ liệu**, nhưng không làm miễn phí việc giữ lịch sử.

### 13.1. Khi nào copy-on-write phù hợp?

Thường đáng cân nhắc khi:

- Đọc nhiều, ghi ít.
- Kích thước collection vừa phải.
- Cần snapshot ổn định cho xử lý song song, undo hoặc preview.
- Muốn giảm gánh nặng khóa khi nhiều reader đọc cùng một giá trị.

Không thích hợp nếu:

- Collection rất lớn và mỗi giây có rất nhiều cập nhật.
- Cần thay đổi hàng nghìn phần tử riêng lẻ trên mỗi yêu cầu.
- Dữ liệu chứa object mutable bên trong khiến snapshot cấu trúc chưa đủ.
- Chính sách giữ lịch sử không có hạn mức.

### 13.2. Cập nhật hàng loạt thay vì copy mỗi lần

Nếu một lệnh muốn cập nhật 1.000 SKU, không nhất thiết phải gọi `setQuantity` 1.000 lần và sao chép map 1.000 lần.

Có thể thiết kế:

```java
static Cart applyBatch(
        Cart current,
        List<QuantityChange> changes
) {
    // 1. Kiểm tra toàn bộ input.
    // 2. Sao chép map một lần.
    // 3. Áp dụng thay đổi trên bản sao cục bộ.
    // 4. Trả một Cart mới nếu toàn bộ lô hợp lệ.
}
```

Đây là phác họa vì `QuantityChange` là kiểu do ứng dụng định nghĩa. Cần quyết định thêm: SKU trùng trong batch, thứ tự lệnh, xử lý lỗi giữa chừng và revision tăng **một lần cho cả batch** hay theo từng lệnh. Điểm chính là **tạo snapshot mới theo ranh giới giao dịch nghiệp vụ**, không máy móc sao chép sau từng phép gán.

## 14. Bất biến và suy luận cục bộ

Với thao tác thuần:

```java
Cart newer = setQuantity(older, "BOOK", 3);
```

ta có thể suy luận:

1. `older.lines()` vẫn biểu diễn cùng các dòng trước lời gọi.
2. `newer.lines()` có số lượng BOOK bằng 3, nếu lời gọi thành công.
3. Những SKU không bị tác động giữ cùng **giá trị**.
4. Revision tăng một, trừ trường hợp no-op theo chính sách demo.
5. Hàm `totalVnd(older)` vẫn cho cùng kết quả khi chạy lại trên `older`.
6. Không có thao tác database, audit hoặc cập nhật UI xảy ra chỉ vì phép tính đã được gọi.

Điều này gần với **referential transparency**: trong mô hình quan sát giá trị và với đầu vào hợp lệ, lời gọi tạo trạng thái mới có thể được suy luận từ tham số. Việc cấp phát object mới không tự làm hỏng tính thuần theo ngữ nghĩa giá trị.

Một hàm trả object mới có thể vẫn **không thuần** nếu nó đọc `System.currentTimeMillis()` hoặc ghi log bên trong. Sự bất biến của kết quả là **điều kiện hỗ trợ**, không phải bằng chứng duy nhất về purity.

### 14.1. Luật “không đổi nguồn”

Có thể biểu diễn quan hệ kiểm thử:

\[
\operatorname{snapshot}(old)\ \text{trước cập nhật}
=
\operatorname{snapshot}(old)\ \text{sau cập nhật}
\]

Đây là quan hệ mạnh hơn việc chỉ kiểm tra `newer` có đúng trường vừa sửa. Một implementation có thể **vừa sửa old vừa trả new**, làm test kết quả new pass nhưng phá toàn bộ hợp đồng phiên bản.

## 15. Hàm thuần không tự quyết định ai giữ trạng thái mới nhất

Giả sử application service có một biến tham chiếu “giỏ hiện tại”:

```java
Cart current = Cart.empty();

Cart next = addLine(
        current,
        new CartLine("BOOK", 100_000L, 2)
);

current = next;
```

Phép `addLine` thuần; nhưng việc **gán biến current** là bước cập nhật **quyền sở hữu trạng thái trong shell**. Không có gì mâu thuẫn với phong cách hàm: ứng dụng cần một nơi quyết định phiên bản nào được công bố.

Trong một UI, có thể là state container; trong server là một aggregate hoặc transaction; trong batch là biến local điều phối.

### 15.1. Một phiên bản cũ có thể vẫn đúng khi không còn “current”

Nếu `old` là snapshot cho báo cáo, việc hệ thống chuyển current sang `new` không khiến `old` sai. Nó chỉ là **trạng thái tại một thời điểm khác**.

Không nên coi mọi object có revision nhỏ là “đối tượng hết hạn không được đọc”. Quyền đọc snapshot cũ, thời gian lưu giữ và tính pháp lý của số liệu phụ thuộc nghiệp vụ.

## 16. Cập nhật đồng thời: immutable không tự ngăn lost update

Một tình huống:

```text
Current: cart v5

Thread A đọc v5 → thêm BOOK → cart v6A
Thread B đọc v5 → thêm PEN  → cart v6B

Thread A ghi current = v6A
Thread B ghi current = v6B

Kết quả cuối: có thể mất thay đổi của Thread A
```

**Mỗi cart vẫn bất biến**, nhưng việc công bố phiên bản mới không được phối hợp. Đây là **lost update**: hai phép tính đúng độc lập, nhưng một bản cập nhật bị ghi đè vì cùng xuất phát từ một phiên bản cũ.

Bất biến giúp **reader không thấy object bị sửa nửa chừng**, nhưng không bảo đảm tất cả thay đổi của writer đều được giữ.

### 16.1. AtomicReference và updater thuần

Nếu muốn quản lý một giỏ hiện tại trong một tiến trình, `AtomicReference<Cart>` có thể làm điểm sở hữu:

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Cart> current =
        new AtomicReference<>(Cart.empty());

current.updateAndGet(cart ->
        addLine(
                cart,
                new CartLine("BOOK", 100_000L, 2)
        )
);
```

Đây là snippet dùng `Cart` và `addLine` từ `ImmutableCartVersionsDemo`; khi viết class ngoài, cần dùng tên kiểu đầy đủ hoặc import phù hợp.

`updateAndGet` có thể **thử gọi lại updater khi compare-and-set thất bại** do cạnh tranh giữa các thread. Vì vậy updater nên:

- Phụ thuộc giá trị `cart` được truyền vào.
- Không gửi email, ghi DB, tăng metric mang ý nghĩa nghiệp vụ hoặc ghi log bắt buộc trong lambda.
- Trả giá trị mới, không sửa object đã chia sẻ.
- Có chính sách rõ khi cập nhật gặp trạng thái khác, ví dụ SKU đã tồn tại.

### 16.2. Vì sao không gọi I/O trong updater?

Anti-pattern:

```java
current.updateAndGet(cart -> {
    paymentGateway.charge(orderId);
    return addLine(cart, requestedLine);
});
```

Đây là phác họa có `paymentGateway`, `orderId` và `requestedLine` do ứng dụng định nghĩa. Nếu updater bị gọi lại do CAS retry, **charge có thể xảy ra nhiều lần** cho một lần cập nhật logical. Ngoài ra, cập nhật state thành công không đồng nghĩa thao tác mạng đã commit theo cùng transaction.

Giải pháp yêu cầu **tách kế hoạch chuyển trạng thái khỏi hiệu ứng**, sau đó xử lý hiệu ứng với idempotency key, transaction/outbox hoặc workflow phù hợp. Không thể giải quyết bài toán thanh toán chỉ bằng một `AtomicReference`.

### 16.3. AtomicReference chỉ đồng bộ trong một nơi cụ thể

`AtomicReference` có thể quản lý một giá trị trong **một JVM**, nhưng:

- Không tự đồng bộ trạng thái giữa nhiều instance server.
- Không đảm bảo sự nhất quán với database hoặc message broker.
- Không tự giải quyết xung đột cập nhật cùng SKU.
- Không tự bảo vệ logic quy tắc vốn yêu cầu transaction nhiều bản ghi.

Với database, thường cần **optimistic locking bằng version kiểm tra tại thời điểm ghi**, hoặc một cơ chế transaction phù hợp.

## 17. Revision trong record khác optimistic locking

`Cart.revision` trong demo chỉ là **metadata tính toán**: mỗi thao tác tạo thay đổi tăng một.

Để dùng làm **optimistic concurrency control**, cần một điểm ghi đáng tin cậy kiểm tra giá trị phiên bản hiện tại:

```text
Client đọc cart revision = 5
Client tính newCart từ revision 5
UPDATE carts
    SET payload = ..., revision = 6
    WHERE cart_id = ... AND revision = 5

Nếu số hàng bị cập nhật = 0:
    một writer khác đã thay đổi bản ghi
    → báo conflict hoặc tính lại theo policy
```

Đây là **pseudocode**, không phải SQL copy-paste production. Cú pháp, transaction và kiểm tra rows affected phụ thuộc hệ quản trị và ORM.

Nếu bỏ điều kiện `revision = 5` và cứ ghi payload mới, hai writer vẫn có thể ghi đè nhau, dù `Cart` trong Java là immutable.

### 17.1. Không được nhầm “revision = 6” là bằng chứng lịch sử

Nếu hai request độc lập từ revision 5 đều tạo revision 6, **cả hai bản mới đều có số 6**. Chỉ cơ chế quyết định cập nhật nào được commit mới xác định phiên bản current thật. Một counter trong immutable object **không tự đảm bảo tính duy nhất toàn cục**.

### 17.2. Refactor sang immutable không xóa race ở ranh giới

Các phiên bản immutable có thể làm phần tính toán an toàn hơn để chia sẻ, nhưng **đọc current → tính next → ghi current** là một giao thức cần đồng bộ nếu có nhiều writer.

Đó là lý do luôn tách hai câu hỏi:

1. **Bản thân trạng thái có bị sửa sau khi tạo không?**
2. **Ai có quyền chọn/công bố trạng thái mới nhất?**

## 18. So sánh với cập nhật tại chỗ trong OOP

Lập trình hướng đối tượng có thể dùng một object mutable đóng gói logic:

```java
final class MutableCart {
    private final Map<String, Integer> quantities =
            new java.util.HashMap<>();

    void setQuantity(String sku, int quantity) {
        quantities.put(sku, quantity);
    }

    int quantityOf(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
```

Một object như vậy **không mặc nhiên là thiết kế xấu**. Nếu:

- Có một owner duy nhất.
- Cập nhật thường xuyên trên cấu trúc lớn.
- Có transaction/lock được quản lý rõ.
- Không cần giữ nhiều snapshot.

thì mutable model có thể dễ dùng và hiệu quả.

Nhưng khi cần **undo, audit, xử lý nhiều người đọc, tái hiện kết quả hoặc tính theo những snapshot độc lập**, immutable value updates thường giảm chi phí suy luận.

### 18.1. Đánh giá theo nhu cầu, không theo trường phái

| Tiêu chí | Mutable in-place | Tạo phiên bản bất biến |
| --- | --- | --- |
| Cập nhật một collection lớn | Thường ít sao chép hơn | Có chi phí tạo giá trị/cấu trúc mới |
| Giữ trạng thái trước thay đổi | Cần copy/log riêng | Có thể giữ tham chiếu snapshot cũ |
| Alias/đọc đồng thời | Cần quản lý đồng bộ/ownership chặt | Dễ chia sẻ dữ liệu sau khi xây dựng |
| Kiểm thử chuyển trạng thái | Có thể cần setup/reset object | Thường chỉ cần input → expected output |
| Undo/redo | Cần lưu inverse command hoặc snapshot | Chọn lại snapshot cũ hoặc tạo revision mới |
| Lỗi/transaction ngoài hệ thống | Vẫn phải thiết kế | Vẫn phải thiết kế |
| Bộ nhớ khi giữ nhiều phiên bản | Phụ thuộc cơ chế history | Có thể tăng mạnh nếu copy toàn bộ |

Chọn theo **kích thước, tần suất ghi, số người đọc, yêu cầu lịch sử và độ phức tạp vận hành**. Không nên đưa mọi dữ liệu vào persistent collection nếu workload không cần.

## 19. Ví dụ nested updates: không được sửa object con

Một lỗi thường gặp:

```java
record Order(List<MutableLine> lines) {}

Order updated = new Order(
        List.copyOf(old.lines())
);

updated.lines().get(0).setQuantity(3);
```

Đây là **đoạn phác họa có `MutableLine`**, nhưng nó minh họa bẫy: danh sách mới chứa **cùng tham chiếu mutable**. Thay đổi số lượng qua `updated` sẽ làm `old` quan sát được thay đổi ở chính object con ấy.

Cách suy luận đúng:

```text
Update path:
    Order
      └── List<Line>
            └── Line.quantity

Tạo các giá trị mới trên đường thay đổi:
    new Line(quantity=3)
    new List với Line mới tại vị trí đó
    new Order chứa List mới

Các Line khác không đổi:
    có thể chia sẻ nếu chúng là immutable
```

Trong chương trình `ImmutableCartVersionsDemo`, `setQuantity` làm đúng điều này: tạo `CartLine` mới cho BOOK, tạo map mới và tạo `Cart` mới.

### 19.1. Bất biến sâu không có nghĩa copy toàn bộ vô điều kiện

Nếu những node không đổi đều bất biến, chia sẻ chúng an toàn và tiết kiệm hơn. Deep copy cả một đồ thị lớn mỗi lần có thể là chi phí không cần thiết.

Điều kiện then chốt là **không có đường tham chiếu nào cho phép người ngoài sửa phần tử đã được chia sẻ** theo hợp đồng giá trị.

## 20. Cập nhật theo lệnh (command) và biểu diễn lỗi như dữ liệu

Khi số kiểu thay đổi tăng lên, có thể biểu diễn lệnh:

```java
sealed interface CartCommand
        permits AddLine, SetQuantity, RemoveLine {}

record AddLine(String sku, long priceVnd, int quantity)
        implements CartCommand {}

record SetQuantity(String sku, int quantity)
        implements CartCommand {}

record RemoveLine(String sku)
        implements CartCommand {}
```

Đây là phác họa để minh họa cách biểu diễn **ý định thay đổi** bằng dữ liệu. Các record lệnh cần kiểm tra invariant ở constructor trước khi dùng trong ứng dụng thật.

Một hàm:

```text
apply(currentCart, command) → updatedCart
```

có thể được kiểm thử với nhiều lệnh và dùng lại từ HTTP, CLI hoặc batch.

Nếu có lỗi nghiệp vụ thường gặp như SKU thiếu/trùng, có thể chuyển sang:

```text
apply(currentCart, command)
    → Success(updatedCart)
    → Failure(UnknownSku | DuplicateSku | InvalidQuantity)
```

Đây là trực giác kiểu `Result/Either`. **JDK 17 không có generic `Result` chuẩn**; nếu cần, dùng sealed interface domain hoặc thư viện có hợp đồng rõ. Đừng bắt mọi `Exception` và trả `Optional.empty()`, vì sẽ làm mất nguyên nhân.

### 20.1. State là dữ liệu, hiệu ứng là ranh giới

Một use case tốt thường có hai bước:

```text
(1) pure:
    currentCart + command → decision / candidateCart

(2) effect boundary:
    kiểm tra conflict → lưu trạng thái → phát sự kiện / trả response
```

Mô hình này chuẩn bị cho việc học **State** trong functional programming và cách hợp thành các phép chuyển trạng thái, nhưng không yêu cầu tự xây một Monad framework chỉ để chỉnh số lượng giỏ.

## 21. Kiểm thử: bảo vệ giá trị cũ và giá trị mới

Hai nhóm test quan trọng nhất:

1. **Kết quả mới đúng**: dòng hàng được thêm/xóa/cập nhật, số tiền và revision đúng.
2. **Kết quả cũ vẫn nguyên**: object đầu vào và các snapshot trước không bị đổi sau thao tác.

Nhiều test chỉ kiểm tra nhóm 1, bỏ sót một implementation vừa sửa `current` vừa trả một object mới.

### 21.1. JUnit 5: kiểm tra toàn bộ chuỗi phiên bản

Đặt `ImmutableCartVersionsDemo.java` trong nguồn chính và tệp sau trong nguồn test có JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class ImmutableCartVersionsDemoTest {

    private static ImmutableCartVersionsDemo.CartLine line(
            String sku,
            long price,
            int quantity
    ) {
        return new ImmutableCartVersionsDemo.CartLine(
                sku, price, quantity
        );
    }

    @Test
    void oldVersionsKeepTheirOriginalValues() {
        var v0 = ImmutableCartVersionsDemo.Cart.empty();

        var v1 = ImmutableCartVersionsDemo.addLine(
                v0, line("BOOK", 100_000L, 2)
        );

        var v2 = ImmutableCartVersionsDemo.addLine(
                v1, line("PEN", 40_000L, 1)
        );

        var v3 = ImmutableCartVersionsDemo.setQuantity(
                v2, "BOOK", 3
        );

        var v4 = ImmutableCartVersionsDemo.removeLine(
                v3, "PEN"
        );

        assertEquals(0L, v0.totalVnd());
        assertEquals(200_000L, v1.totalVnd());
        assertEquals(240_000L, v2.totalVnd());
        assertEquals(340_000L, v3.totalVnd());
        assertEquals(300_000L, v4.totalVnd());

        assertEquals(2, v1.lines().get("BOOK").quantity());
        assertEquals(2, v2.lines().get("BOOK").quantity());
        assertEquals(3, v3.lines().get("BOOK").quantity());

        assertEquals(0L, v0.revision());
        assertEquals(1L, v1.revision());
        assertEquals(2L, v2.revision());
        assertEquals(3L, v3.revision());
        assertEquals(4L, v4.revision());
    }

    @Test
    void cartCopiesCallerMapAndBlocksMutation() {
        var mutable = new java.util.TreeMap<
                String, ImmutableCartVersionsDemo.CartLine>();

        mutable.put(
                "BOOK", line("BOOK", 100_000L, 2)
        );

        var cart = new ImmutableCartVersionsDemo.Cart(
                0L, mutable
        );

        mutable.put(
                "PEN", line("PEN", 40_000L, 1)
        );

        assertEquals(1, cart.lines().size());

        assertThrows(
                UnsupportedOperationException.class,
                () -> cart.lines().put(
                        "BAG", line("BAG", 10_000L, 1)
                )
        );
    }

    @Test
    void setSameQuantityIsNoOp() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var same = ImmutableCartVersionsDemo.setQuantity(
                v1, "BOOK", 2
        );

        assertSame(v1, same);
        assertEquals(1L, same.revision());
    }

    @Test
    void otherBranchDoesNotChangeOriginalVersion() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var branchA = ImmutableCartVersionsDemo.setQuantity(
                v1, "BOOK", 3
        );

        var branchB = ImmutableCartVersionsDemo.addLine(
                v1, line("PEN", 40_000L, 1)
        );

        assertEquals(200_000L, v1.totalVnd());
        assertEquals(300_000L, branchA.totalVnd());
        assertEquals(240_000L, branchB.totalVnd());
        assertEquals(1L, v1.revision());
        assertEquals(2L, branchA.revision());
        assertEquals(2L, branchB.revision());
    }

    @Test
    void invalidCommandsDoNotModifyInput() {
        var v1 = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("BOOK", 100_000L, 2)
        );

        var expected = new ImmutableCartVersionsDemo.Cart(
                1L, Map.of("BOOK", line("BOOK", 100_000L, 2))
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.addLine(
                        v1, line("BOOK", 80_000L, 1)
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.setQuantity(
                        v1, "MISSING", 3
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> ImmutableCartVersionsDemo.removeLine(
                        v1, "MISSING"
                )
        );

        assertEquals(expected, v1);
    }

    @Test
    void arithmeticOverflowIsExplicit() {
        var cart = ImmutableCartVersionsDemo.addLine(
                ImmutableCartVersionsDemo.Cart.empty(),
                line("EXPENSIVE", Long.MAX_VALUE, 2)
        );

        assertThrows(
                ArithmeticException.class,
                cart::totalVnd
        );
    }
}
```

### 21.2. Bài test `branchA`/`branchB` nhấn mạnh điều gì?

Cùng một `v1` có thể tạo hai kết quả **đều mang revision 2** vì mỗi nhánh tăng một lần. Hai kết quả này không tự động được coi là “cùng phiên bản thứ hai” trong database. Đây là lý do số revision bên trong value object không phải unique ID của một lịch sử toàn cục.

### 21.3. Test constructor phòng vệ có giá trị riêng

Nếu quên copy map trong `Cart`, test `cartCopiesCallerMapAndBlocksMutation` sẽ cho thấy việc thay đổi map gốc làm “snapshot” đổi số dòng.

Đừng chỉ kiểm tra `cart.lines().put` bị cấm. Một `Collections.unmodifiableMap(mutable)` cũng sẽ cấm `put` qua wrapper nhưng **vẫn thay đổi khi caller sửa `mutable`**. Cần kiểm tra cả hai hướng aliasing.

## 22. Kiểm thử tính chất với nhiều đầu vào

Bên cạnh example tests, có thể phát biểu một số luật:

### 22.1. Tổng của giỏ khi thêm dòng chưa có SKU

Với `line.amountVnd() >= 0` và không có overflow:

\[
total(addLine(cart,line)) =
total(cart)+line.amountVnd()
\]

Tiền đề quan trọng:

- `line.sku()` chưa tồn tại trong cart.
- Mọi giá/số lượng hợp lệ.
- Tổng sau khi thêm nằm trong miền `long`.
- Phép thêm thành công và không có thuế/phí khác tính theo giỏ.

Nếu ứng dụng có **ngưỡng miễn phí vận chuyển** hoặc **giảm giá theo nhóm hàng**, công thức trên có thể đúng cho **subtotal** nhưng không đúng cho **total payable**.

### 22.2. Xóa dòng vừa thêm

Khi `sku` ban đầu chưa có:

```text
removeLine(addLine(cart, line), line.sku())
    có cùng nội dung dòng với cart
```

Nhưng **không bằng nhau theo record `Cart.equals`** trong demo nếu tính cả `revision`, vì hai thao tác thay đổi thành công làm revision tăng hai lần.

Đây là khác biệt quan trọng giữa:

- **Bằng nhau về nội dung nghiệp vụ**: `cart.lines().equals(restored.lines())`.
- **Bằng nhau cả metadata phiên bản**: `cart.equals(restored)`.

Đừng viết một property test sai chỉ vì bỏ qua revision.

### 22.3. Cập nhật cùng số lượng không thay đổi trạng thái

```text
setQuantity(cart, sku, currentQuantity) == cart
```

Điều này đúng theo **chính sách no-op của demo**. Hệ thống khác có thể quyết định mọi lệnh được ghi thành revision mới, kể cả thay đổi không làm đổi dữ liệu. Khi ấy phải sửa hợp đồng và test tương ứng.

### 22.4. Bất biến của các SKU không bị tác động

Nếu chỉ đổi số lượng BOOK:

```text
for every sku != "BOOK":
    new.lines[sku] == old.lines[sku] về giá trị
```

Đây là một quan hệ hay để bắt lỗi vô tình thay đơn giá hoặc xóa dòng khác trong lúc update.

## 23. Versioning trong API, UI và batch

### 23.1. Giao diện người dùng

Một UI có thể giữ:

```text
initialCart
editedCart
savedCart
```

`editedCart` là phiên bản tính từ tương tác người dùng; `initialCart` có thể dùng để phát hiện thay đổi chưa lưu. Bất biến làm việc so sánh và hiển thị preview dễ suy luận hơn.

Tuy nhiên, UI vẫn cần một **state holder** cập nhật `editedCart` và phát sự kiện render. Không có ứng dụng tương tác nào thoát khỏi chuyện quản lý trạng thái hiện tại.

### 23.2. API HTTP

Một API có thể trả `CartDto(revision, lines)` để client gửi lại version khi cập nhật. Server phải **kiểm tra xung đột tại kho lưu trữ**, không chỉ tin revision client gửi. Quy tắc optimistic lock còn phải xử lý phân quyền, validation và retry.

### 23.3. Batch processing

Một batch có thể đọc snapshot dữ liệu, chạy một loạt các phép biến đổi thuần và chỉ ghi kết quả sau khi tính xong. Điều này thuận lợi cho **kiểm thử offline**, chạy lại với input đã lưu và so sánh kết quả.

Nhưng nếu batch có side effects như gửi email hoặc ghi giao dịch, muốn replay an toàn phải có transaction/idempotency hoặc cơ chế đánh dấu sự kiện đã xử lý. **Replay hàm thuần an toàn về giá trị không đồng nghĩa replay toàn bộ workflow an toàn về hiệu ứng**.

## 24. Khi nào không nên tạo phiên bản mới sau mọi thao tác?

Có những bối cảnh cần cân nhắc:

- **Bộ đệm I/O:** đọc hàng triệu bytes có thể dùng vùng nhớ mutable được sở hữu độc quyền rồi chuyển thành giá trị cuối khi hoàn tất.
- **Tính toán số lớn:** thuật toán có thể dùng mảng tạm mutable để tối ưu, miễn không làm rò tác dụng phụ.
- **Cấu trúc real-time có tần suất ghi cao:** copy toàn bộ collection trên mỗi item có thể tăng latency/GC.
- **Tương tác với ORM:** entity mutable thuộc transaction cần được quản lý theo hợp đồng ORM; có thể chuyển sang DTO bất biến ở ranh giới domain.
- **Cache nội bộ:** lưu memo kết quả thuần có thể có mutable state kín, nhưng cần kiểm soát kích thước, eviction và thread-safety.
- **Dữ liệu đầu vào lớn:** snapshot toàn bộ có thể vượt ngân sách heap; cần phân trang, immutable chunks hoặc streaming có owner rõ.

**Một thao tác mutable cục bộ không làm mất tinh thần lập trình hàm** nếu không bị quan sát từ ngoài và kết quả công bố có ngữ nghĩa giá trị. Ngược lại, một lớp bọc immutable trên nguồn mutable vẫn có thể gây sai nếu không bảo vệ alias.

### 24.1. Quy tắc chọn thiết kế

| Nhu cầu | Cách tiếp cận đáng cân nhắc |
| --- | --- |
| Có nhiều reader và ít writer | Immutable snapshot hoặc copy-on-write |
| Cần undo/preview/diff | Giữ phiên bản theo value hoặc lưu history |
| Trạng thái lớn, cập nhật nhỏ liên tục | Persistent collection có structural sharing |
| Nhiều thay đổi trên cùng một lô | Mutable builder cục bộ, freeze một lần |
| Cập nhật nhiều writer trong một JVM | Immutable state + atomic publication/CAS |
| Cập nhật nhiều writer qua nhiều server | Optimistic lock/transaction trên storage |
| Dữ liệu nested mutable | Thiết kế value object và defensive copying |
| Chỉ có một owner, không cần history | Mutable model có kiểm soát có thể phù hợp |

Không có một cấu trúc luôn thắng trong mọi trường hợp. Chọn theo **mục tiêu về đúng nghĩa, dễ suy luận, throughput, memory và ranh giới sở hữu trạng thái**.

## 25. Những nhầm lẫn thường gặp

**“Thêm field `version` nghĩa là dữ liệu bất biến.”** Sai. Một map mutable có thể vẫn bị sửa dưới cùng version.

**“Record Java là bất biến sâu.”** Sai. Record chứa array, collection hoặc đối tượng mutable cần phòng vệ.

**“`final` làm collection không thể sửa.”** Sai. `final` chỉ ngăn gán lại tham chiếu.

**“`Collections.unmodifiableList(source)` tạo snapshot.”** Sai nếu nguồn mutable vẫn bị sửa. Nó thường là read-only view.

**“`List.copyOf` sao chép sâu mọi phần tử.”** Sai. Nó chỉ bảo vệ cấp container và không chấp nhận phần tử null.

**“`Map.copyOf` luôn giữ insertion order.”** Không có cam kết như vậy. Cần chọn cấu trúc có hợp đồng thứ tự phù hợp.

**“Mỗi phiên bản mới bắt buộc phải có object identity mới.”** Không. Với no-op, trả lại instance cũ có thể giữ đúng ngữ nghĩa.

**“Chỉ dùng immutable thì không có lost update.”** Sai. Nhiều writer vẫn có thể cùng tính từ trạng thái cũ và công bố kết quả đè nhau.

**“Revision trong record tự tạo optimistic locking.”** Sai. Phải kiểm tra revision tại điểm ghi đáng tin cậy.

**“Có hai nhánh cùng revision thì dữ liệu hỏng.”** Không nhất thiết. Hai giá trị có thể được tạo từ cùng một base; hệ thống lưu trữ mới quyết định lịch sử current.

**“Immutable nghĩa là phải deep copy tất cả dữ liệu sau mỗi cập nhật.”** Sai. Những phần tử bất biến không đổi có thể chia sẻ; persistent data structures còn chia sẻ node nội bộ.

**“Persistent data structure luôn được lưu vào database.”** Sai. “Persistent” ở đây nói về khả năng giữ phiên bản cũ của cấu trúc.

**“Copy-on-write luôn nhanh hơn setter.”** Sai. Nó có chi phí cấp phát và sao chép, nhất là với collection lớn, ghi nhiều.

**“Lưu mọi phiên bản không tốn RAM vì GC.”** Sai. Còn tham chiếu trong history thì phiên bản vẫn có thể được giữ lại trong heap.

**“Undo bằng snapshot tự hoàn tác email và thanh toán.”** Sai. Side effect ngoài cần quy trình bù trừ/transaction riêng.

**“Một updater trong `AtomicReference.updateAndGet` chỉ chạy đúng một lần.”** Không có bảo đảm; CAS retry có thể gọi lại hàm.

**“Có thể gọi payment gateway trong updateAndGet để code gọn.”** Nguy hiểm vì hàm có thể được gọi lại và gây giao dịch lặp.

**“Tạo bản mới là đủ để hàm thuần.”** Không nếu nó vẫn đọc clock, dùng random ngầm hoặc ghi log/DB.

**“Trạng thái bất biến đảm bảo mọi phép tính đều đúng.”** Không. Logic vẫn có thể sai quy tắc hoặc tràn số.

## 26. Bài tập vận dụng

### Bài 1 — Quan sát aliasing

Tạo một `HashMap<String,Integer>`, gán hai biến cùng tham chiếu, sửa qua biến đầu và xem kết quả qua biến thứ hai. Sau đó dùng copy-on-write để tạo hai map có giá trị khác nhau mà không sửa map gốc.

### Bài 2 — Read-only view và snapshot

Tạo `ArrayList<String>` chứa BOOK. Dùng `Collections.unmodifiableList` và `List.copyOf`. Thêm PEN vào list nguồn. Kết quả của hai biến khác nhau thế nào? Vì sao kiểm tra `UnsupportedOperationException` chưa đủ để chứng minh snapshot?

### Bài 3 — Bẫy immutable nông

Tạo `record Team(List<MutableMember> members)`. Dù constructor dùng `List.copyOf`, bên ngoài có thể đổi tên của một `MutableMember` không? Hãy chuyển `MutableMember` thành kiểu giá trị bất biến và thiết kế phương thức cập nhật một member.

### Bài 4 — Array trong record

Viết `record Document(byte[] bytes)` có clone ở constructor và accessor. Vì sao không nên trả lại trực tiếp mảng trong accessor? `record.equals` tự sinh có so sánh mảng theo nội dung hay không? Đề xuất cách có ngữ nghĩa so sánh đúng.

### Bài 5 — Viết wither

Mở rộng `Profile` với `withLocale` và `withDisplayName`. Gọi liên tiếp hai method. Kiểm tra `before` vẫn có các field cũ và giá trị mới đúng. Khi giá trị không đổi, có thể trả `this` trong điều kiện nào?

### Bài 6 — Giỏ hàng nhiều phiên bản

Chạy ví dụ `ImmutableCartVersionsDemo` và ghi lại total của `v0` đến `v4`. Viết thêm thao tác `replaceUnitPrice` với invariant giá không âm. Kiểm tra giá tại `v2` không đổi khi tạo bản có giá mới.

### Bài 7 — Test đầu vào không bị sửa

Tạo `TreeMap` mutable và xây `Cart` từ map ấy. Thay map nguồn sau constructor; `cart.lines()` có được thay đổi không? Viết JUnit test bảo vệ cả trường hợp caller sửa map nguồn và thử sửa map qua accessor.

### Bài 8 — Revision và no-op

Theo demo, `setQuantity(cart,sku,currentQuantity)` trả cùng instance và giữ revision. Nếu yêu cầu nghiệp vụ là “mọi yêu cầu thay đổi được ghi như một event”, bạn sẽ sửa chính sách revision như thế nào? Hai cách khác nhau ảnh hưởng ra sao tới undo và audit?

### Bài 9 — Property-based test về subtotal

Với `CartLine` chưa có SKU trùng, giá/số lượng hợp lệ và không overflow, kiểm tra:

```text
total(addLine(cart, line)) ==
    total(cart) + line.amountVnd()
```

Hãy tạo nhiều dữ liệu đầu vào với seed cố định, ghi lại phản ví dụ nếu có. Vì sao cần tiền đề chống overflow?

### Bài 10 — Luật xóa dòng vừa thêm

Cho `next = removeLine(addLine(cart, line), line.sku())`. So sánh `next.lines()` với `cart.lines()`; liệu `next.equals(cart)` có luôn đúng không? Giải thích vai trò của revision.

### Bài 11 — Nhánh song song từ cùng gốc

Từ `v1`, tạo nhánh A tăng BOOK lên 3 và nhánh B thêm PEN. Vì sao hai nhánh cùng có revision 2? Hãy đề xuất một chính sách merge hoặc phát hiện conflict nếu một UI cần tổng hợp cả hai.

### Bài 12 — Lost update trong server

Hai request đồng thời đọc revision 5, cùng tính revision 6 rồi lưu. Vì sao bất biến không ngăn update bị mất? Viết pseudocode cập nhật database chỉ khi revision chưa đổi và chỉ rõ cách xử lý khi không có dòng nào được cập nhật.

### Bài 13 — AtomicReference updater

Dùng `AtomicReference<Cart>` để công bố current state. Viết updater thuần thêm dòng hàng. Vì sao không nên tăng một bộ đếm nghiệp vụ hoặc gửi notification **bên trong** lambda truyền cho `updateAndGet`? Nêu một phương án gửi notification sau khi update thành công với idempotency phù hợp.

### Bài 14 — Bộ nhớ của lịch sử

Giả sử mỗi bản map có 100.000 SKU và ứng dụng giữ 10.000 bản được tạo bằng copy toàn map. Hãy phân tích rủi ro heap và GC. Một persistent tree/trie hoặc giới hạn lưu history có thể thay đổi hình dạng chi phí như thế nào?

### Bài 15 — Cập nhật theo lô

Một lệnh thay số lượng 500 SKU. So sánh gọi `setQuantity` 500 lần với một hàm `applyBatch` sao chép map một lần. Nêu cách xác định revision, SKU không tồn tại, lệnh trùng SKU và chính sách all-or-nothing.

### Bài 16 — Kết hợp Stream với bản bất biến

Từ `cart.lines().values().stream()`, xây một báo cáo subtotal theo SKU. Callback nào có thể giữ thuần? Vì sao không nên dùng `peek` hoặc `map` để sửa `cart` trong lúc duyệt? Nếu dùng `Collectors.toMap`, cần xử lý khóa trùng và hợp đồng map kết quả ra sao?

### Bài 17 — Snapshot và event sourcing

Một hệ thống lưu trạng thái giỏ hàng mỗi lần cập nhật. Hệ thống đó đã là event sourcing chưa? Phân biệt snapshot của `Cart` với các event `LineAdded`/`QuantityChanged` và replay. Nêu thêm một rủi ro khi replay event có side effect.

### Bài 18 — Refactor có đo đạc

Chọn một aggregate có mutable Map trong ứng dụng mẫu. Đề xuất chuyển sang immutable update, rồi lập kế hoạch đo thời gian, allocation, GC pressure, số reader/writer và kích thước dữ liệu. Trường hợp nào bạn sẽ giữ mutable state có quản lý ownership thay vì copy-on-write?

### Câu hỏi tự kiểm tra

**Nếu một method trả `new Cart(...)` và tăng revision nhưng vẫn giữ tham chiếu tới một `Map` mutable do caller sở hữu, có thể kết luận phiên bản cũ bất biến không?**

**Không.** Tạo object mới và tăng revision không cô lập được một map có thể bị sửa qua alias. Để bảo đảm trạng thái cũ không đổi theo hợp đồng, cần **sao chép phòng vệ** ở ranh giới, dùng các phần tử bất biến hoặc cách quản lý quyền sở hữu tương đương, và kiểm tra không có đường truy cập nào khiến caller sửa được dữ liệu đã công bố.

## 27. Tổng kết

**Tạo phiên bản dữ liệu mới thay vì sửa dữ liệu cũ** là một cách đưa thay đổi trạng thái về mô hình giá trị:

1. **Phép cập nhật nhận trạng thái cũ và trả trạng thái mới**, không sửa những giá trị người khác đang dùng. Nhờ đó việc suy luận, kiểm thử, preview và undo trở nên rõ ràng.
2. **Bất biến phải được bảo vệ xuyên qua tham chiếu và các thành phần lồng nhau.** `record` và `final` hữu ích nhưng không thay thế defensive copy, lựa chọn phần tử bất biến và quản lý ownership. Read-only view không đồng nghĩa snapshot.
3. **Cân nhắc chi phí và đồng thời.** Copy-on-write cấp map có thể tốn bộ nhớ nếu giữ nhiều bản; persistent data structures tận dụng structural sharing. Immutable snapshots giảm rủi ro reader nhìn thấy trạng thái bị sửa, nhưng **không tự ngăn lost update hoặc thay thế database concurrency control**.

Hãy đặt phần **tính ra phiên bản kế tiếp** trong lõi thuần và đặt việc **công bố, lưu, đồng bộ và phát sinh tác dụng phụ** trong những ranh giới có trách nhiệm rõ. Đó là cách dùng dữ liệu bất biến như một công cụ thiết kế thực tế của lập trình hàm, thay vì chỉ thêm từ khóa `final` hoặc một trường `version` rồi hy vọng mọi trạng thái sẽ tự an toàn.
