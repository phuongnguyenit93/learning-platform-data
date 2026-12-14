# Vi phạm hợp đồng equals, hashCode, comparator và collection

## Mục tiêu học tập

Trong Java, hai đối tượng có thể cùng biểu diễn một giá trị nghiệp vụ nhưng là **hai đối tượng khác nhau trên heap**. Để biết chúng có “bằng nhau” hay không, chương trình dùng `equals`; để đặt chúng vào cấu trúc băm, `HashMap` và `HashSet` còn phụ thuộc `hashCode`; để sắp xếp và nhận biết phần tử trùng trong `TreeSet` hoặc khóa tương đương trong `TreeMap`, chương trình dùng `Comparator` hoặc `Comparable`.

Những phương thức này không tồn tại độc lập. Chúng tham gia vào **hợp đồng ngữ nghĩa** của Java Collections Framework. Chỉ một lỗi nhỏ, như override `equals` nhưng quên `hashCode`, dùng phép trừ để so sánh số nguyên, hoặc thay đổi khóa sau khi thêm vào map, có thể khiến `contains`, `get`, `put`, `remove` và thao tác sắp xếp đưa ra kết quả bất ngờ.

Sau bài học, bạn có thể:

- Phát biểu đúng các tính chất của hợp đồng `Object.equals` và `Object.hashCode`.
- Giải thích quan hệ giữa `equals`, `hashCode` và các collection dựa trên băm.
- Viết comparator thỏa các tính chất về dấu, tính bắc cầu và các phần tử so sánh bằng 0.
- Phân biệt **đồng nhất đối tượng**, **bằng nhau theo giá trị** và **tương đương theo thứ tự**.
- Hiểu vì sao `HashSet` và `TreeSet` có thể cho kết quả khác nhau khi so sánh không nhất quán với `equals`.
- Nhận diện các mẫu lỗi thường gặp bằng phân tích tĩnh, kiểm thử có chủ đích và review hợp đồng nghiệp vụ.
- Xử lý cảnh báo của công cụ Java trong IDE, build, CI mà không nhầm **mẫu đáng ngờ** với **lỗi chắc chắn xảy ra**.

Bài thuộc chương **Luật và mẫu lỗi** của học phần phân tích tĩnh mã nguồn và bytecode Java. Nội dung tập trung vào các quy tắc phát hiện lỗi có thể liên quan đến `equals`, `hashCode`, `Comparator`, `Comparable` và collection, đồng thời chỉ ra giới hạn của việc nhận diện lỗi bằng các pattern cú pháp.

## 1. Trước hết: ba kiểu quan hệ thường bị nhầm

Xét hai đối tượng có cùng mã khách hàng:

```java
record CustomerId(String value) {}

CustomerId first  = new CustomerId("C-102");
CustomerId second = new CustomerId("C-102");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Ở đây:

- `first == second` so sánh **danh tính tham chiếu**: có trỏ tới cùng một đối tượng không?
- `first.equals(second)` so sánh theo **hợp đồng bằng nhau theo giá trị** do kiểu `CustomerId` xác định.
- Một `Comparator<CustomerId>` có thể xác định **thứ tự sắp xếp**, đồng thời dùng kết quả `compare(a, b) == 0` để xác định **tương đương theo thứ tự**.

Không được mặc định ba quan hệ này giống nhau.

### 1.1. Hình dung sự khác biệt

```mermaid
flowchart TD
    A["Hai biến first, second"] --> B{"first == second?"}
    B -->|"Không"| C["Hai đối tượng khác nhau"]
    C --> D{"first.equals(second)?"}
    D -->|"Có"| E["Bằng nhau theo hợp đồng giá trị"]
    E --> F{"comparator.compare(first, second) == 0?"}
    F -->|"Có"| G["Tương đương đối với collection có sắp xếp"]
    F -->|"Không"| H["Comparator phân biệt hai giá trị"]
```

Một comparator có thể cố ý chỉ xem **một trường**; hai đối tượng khác nhau theo `equals` vẫn có thể nhận `compare == 0`. Điều này hợp lệ với một số mục đích sắp xếp, nhưng có hệ quả quan trọng khi dùng trong `TreeSet` và `TreeMap`.

### 1.2. Hợp đồng chứ không chỉ cú pháp

Java compiler kiểm tra phương thức có khai báo hợp lệ, kiểu trả về đúng và có override hợp pháp hay không. Nhưng `javac` thông thường **không chứng minh tổng quát** rằng mọi phép triển khai `equals` là đối xứng, mọi `hashCode` phù hợp với `equals` hoặc mọi comparator có tính bắc cầu.

Static analyzer tìm những **mẫu lỗi gợi ý vi phạm hợp đồng**, đôi khi dựa trên AST, bytecode, CFG hoặc luồng dữ liệu. Với logic nghiệp vụ phức tạp, công cụ có thể cảnh báo thiếu chính xác hoặc bỏ sót sai lệch.

## 2. Năm tính chất cốt lõi của `Object.equals`

Hợp đồng của `equals` được mô tả bằng các tính chất sau, đối với những tham chiếu đối tượng khác `null` và trong điều kiện thông tin dùng để so sánh không thay đổi:

1. **Phản xạ (*reflexive*):** `x.equals(x)` phải là `true`.
2. **Đối xứng (*symmetric*):** `x.equals(y)` và `y.equals(x)` phải cho cùng kết quả.
3. **Bắc cầu (*transitive*):** nếu `x.equals(y)` và `y.equals(z)` đều `true`, thì `x.equals(z)` cũng phải `true`.
4. **Nhất quán (*consistent*):** gọi lặp lại phải trả cùng kết quả khi dữ liệu có ý nghĩa cho phép so sánh không thay đổi.
5. **Khác `null`:** với mọi `x != null`, `x.equals(null)` phải là `false`.

Một số mô tả gọi đây là **quan hệ tương đương** (*equivalence relation*) trên tập đối tượng khác null. Hợp đồng này không cho phép ta xem `equals` như một hàm tùy ý trả về boolean.

### 2.1. Sai phản xạ

```java
final class BrokenKey {
    private final String code;

    BrokenKey(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return false; // Sai: bản thân đối tượng cũng không bằng chính nó.
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}
```

Trong đoạn minh họa, `key.equals(key)` là `false`. Tuy nhiên, một vài collection có thể dùng kiểm tra danh tính hoặc cách tối ưu riêng và **vẫn xử lý một số thao tác có vẻ đúng**. Không nên dựa vào một thử nghiệm `HashSet.contains(key)` đơn lẻ để cho rằng hợp đồng `equals` đã hợp lệ.

### 2.2. Sai đối xứng do lớp cha và lớp con

Một bẫy kinh điển là lớp cha so sánh bằng `instanceof`, còn lớp con yêu cầu thêm thuộc tính riêng.

```java
import java.util.Objects;

class DocumentId {
    final String id;

    DocumentId(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof DocumentId other)) {
            return false;
        }
        return Objects.equals(id, other.id);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(id);
    }
}

final class VersionedDocumentId extends DocumentId {
    final int version;

    VersionedDocumentId(String id, int version) {
        super(id);
        this.version = version;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof VersionedDocumentId other)) {
            return false;
        }
        return super.equals(other) && version == other.version;
    }

    @Override
    public int hashCode() {
        return 31 * super.hashCode() + Integer.hashCode(version);
    }
}
```

Với:

```java
DocumentId base = new DocumentId("D-7");
DocumentId child = new VersionedDocumentId("D-7", 2);

System.out.println(base.equals(child)); // true
System.out.println(child.equals(base)); // false
```

**Lỗi:** phép so sánh không đối xứng. Một cách thiết kế là dùng `record`, lớp `final` hoặc dùng chính sách phân biệt kiểu rõ ràng, nhất quán. Không có một công thức `getClass()`/`instanceof` phù hợp cho mọi hệ phân cấp; phải chọn theo mô hình miền và không phá tính đối xứng/bắc cầu.

### 2.3. Sai bắc cầu với các tiêu chí so sánh thay đổi

Nếu một lớp so sánh người dùng theo “khoảng cách tuổi không quá 1”:

```java
@Override
public boolean equals(Object obj) {
    if (!(obj instanceof AgeGroup other)) {
        return false;
    }
    return Math.abs(age - other.age) <= 1;
}
```

thì các tuổi 20, 21, 22 có thể tạo:

```text
20 ~ 21     true
21 ~ 22     true
20 ~ 22     false
```

Vì vậy đây **không phải quan hệ tương đương** và không phù hợp làm `equals`. Còn có rủi ro overflow khi lấy hiệu hai số nguyên ở biên; nếu muốn xét “gần nhau” hãy tạo phương thức nghiệp vụ riêng, chẳng hạn `isNearAge`, với kiểu số học phù hợp.

**Nguyên tắc:** nếu yêu cầu là “gần bằng” (*approximately equal*), nhiều khi không nên diễn đạt bằng `Object.equals`.

## 3. Hợp đồng của `hashCode` và quan hệ bắt buộc với `equals`

Quy tắc quan trọng nhất:

> **Nếu hai đối tượng bằng nhau theo `equals` thì chúng bắt buộc phải có cùng `hashCode`.**

Viết logic:

```text
x.equals(y) == true  ⇒  x.hashCode() == y.hashCode()
```

Chiều ngược **không bắt buộc**:

```text
x.hashCode() == y.hashCode()
     KHÔNG suy ra
x.equals(y) == true
```

**Va chạm băm** (*hash collision*) là hợp lệ: hai đối tượng không bằng nhau vẫn có thể cho cùng mã băm. Hợp đồng yêu cầu mã băm nhất quán trong thời gian thông tin dùng cho `equals` không thay đổi và yêu cầu các đối tượng bằng nhau có cùng mã băm.

### 3.1. Mẫu lỗi: override `equals` nhưng không override `hashCode`

```java
final class AccountId {
    private final String value;

    AccountId(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof AccountId other)) {
            return false;
        }
        return value.equals(other.value);
    }

    // Lỗi: kế thừa Object.hashCode() theo danh tính đối tượng.
}
```

Hai instance khác nhau có cùng `value` thì `equals` trả `true`, nhưng `Object.hashCode` thông thường cho mã băm dựa trên danh tính không nhất thiết bằng nhau. Không có bảo đảm giá trị băm của hai instance này sẽ khác nhau trên mọi runtime; điều chắc chắn là **implementation không đảm bảo yêu cầu hợp đồng**.

Hệ quả trong `HashSet`/`HashMap`: hai key được coi là bằng nhau theo `equals` vẫn có thể được đặt ở những vị trí băm khác nhau, khiến tra cứu thất bại hoặc xuất hiện phần tử trùng về mặt giá trị.

### 3.2. Triển khai đúng và bất biến

```java
import java.util.Objects;

final class AccountId {
    private final String value;

    AccountId(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof AccountId other)) {
            return false;
        }
        return value.equals(other.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

Ở đây, `value` là `final` và `String` là immutable. Hai `AccountId` có cùng nội dung sẽ bằng nhau và có cùng mã băm. Với kiểu giá trị đơn giản, cũng có thể dùng `record AccountId(String value)` nếu các semantics tự sinh phù hợp.

### 3.3. `hashCode()` có thể trùng mà vẫn đúng

```java
final class AlwaysCollision {
    private final String id;

    AlwaysCollision(String id) {
        this.id = id;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof AlwaysCollision other
                && id.equals(other.id);
    }

    @Override
    public int hashCode() {
        return 1;
    }
}
```

Implementation này **không vi phạm ràng buộc bắt buộc** giữa `equals` và `hashCode`: các đối tượng bằng nhau chắc chắn có cùng hash 1. Nhưng hiệu năng collection băm có thể kém vì quá nhiều va chạm. **Tính đúng hợp đồng** và **phân bố băm tốt để tối ưu hiệu năng** là hai yêu cầu khác nhau.

## 4. Tại sao `HashMap` và `HashSet` cần cả hai phương thức?

Cách hiểu khái niệm của tra cứu băm:

1. Collection tính `hashCode` của khóa để xác định vùng tìm kiếm/bucket theo triển khai.
2. Trong vùng liên quan, collection dùng quan hệ bằng nhau thích hợp để tìm khóa tương ứng.
3. Khi `hashCode` và `equals` bất nhất, khóa có thể bị lưu ở vùng mà truy vấn bằng đối tượng “bằng nhau” không tìm tới.

```text
AccountId("A-1") --hashCode--> vùng H
AccountId("A-1") --equals----> cùng khóa theo giá trị

Đúng hợp đồng: hai khóa bằng nhau phải cho cùng hash.
Sai hợp đồng: hai khóa bằng nhau có thể cho hash khác.
```

Đây là mô hình để giải thích, **không phải cam kết về chi tiết bucket, thứ tự duyệt hay cấu trúc nội bộ** của mọi triển khai Java.

### 4.1. Dùng khóa giá trị bất biến

```java
record UserKey(String tenant, String userId) {}

Map<UserKey, String> statuses = new HashMap<>();
statuses.put(new UserKey("T1", "U10"), "ACTIVE");

String status = statuses.get(new UserKey("T1", "U10"));
System.out.println(status); // ACTIVE
```

`record` tự tạo `equals` và `hashCode` dựa trên các thành phần khai báo. Với hai thành phần `String` bất biến, đây là lựa chọn đơn giản để làm khóa giá trị, miễn là định nghĩa **tính bằng nhau của nghiệp vụ** đúng bằng tập thành phần đã chọn.

**Lưu ý phiên bản:** `record` là tính năng ngôn ngữ chuẩn từ Java 16.

### 4.2. Vì sao `HashSet` đôi khi vẫn “chạy đúng” với lớp sai?

Một lần thử có thể tình cờ cho hash giống nhau; hoặc collection có những tối ưu dùng danh tính tham chiếu khi so sánh. Điều đó **không** khiến implementation sai hợp đồng trở nên đúng.

Kiểm thử cần tạo **hai instance khác nhau nhưng có cùng giá trị nghiệp vụ**, sau đó kiểm tra:

```java
AccountId a = new AccountId("A-1");
AccountId b = new AccountId("A-1");

assert a != b;
assert a.equals(b);
assert a.hashCode() == b.hashCode();
```

Đoạn này là minh họa điều kiện cần; trong kiểm thử thực tế nên dùng JUnit hoặc cơ chế assert luôn được bật thay vì phụ thuộc `assert` của JVM.

## 5. Lỗi nguy hiểm hơn: thay đổi khóa sau khi đã đưa vào collection

Ngay cả khi `equals` và `hashCode` **nhất quán ở từng thời điểm**, collection băm vẫn có thể hỏng logic nếu thông tin dùng cho chúng thay đổi trong khi đối tượng đang là khóa.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class MutableKey {
    private String code;

    MutableKey(String code) {
        this.code = code;
    }

    void setCode(String code) {
        this.code = code;
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof MutableKey other
                && Objects.equals(code, other.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

Map<MutableKey, String> map = new HashMap<>();
MutableKey key = new MutableKey("A");
map.put(key, "stored");

key.setCode("B");
System.out.println(map.get(key)); // Có thể trả null dù cùng tham chiếu key.
```

Tại thời điểm thêm khóa, hash được tính từ `"A"`. Sau đó, khóa đổi thành `"B"` và hash hiện tại khác. `HashMap` không tự di chuyển entry sang vùng băm mới khi nội dung đối tượng key bị sửa từ bên ngoài.

**Không nên kết luận “cùng object nên HashMap luôn tìm thấy”.** Việc tra cứu phụ thuộc hợp đồng hash/equality của khóa trong thời gian nó nằm trong collection.

### 5.1. Vấn đề không được sửa chỉ bằng cách cache hash

Nếu cache mã băm cũ nhưng `equals` tiếp tục phụ thuộc một trường có thể đổi, hai đối tượng được xem là bằng nhau sau thay đổi có thể có hash khác; hợp đồng lại bị vi phạm. Cần thiết kế **định danh bất biến**, thay vì vá lỗi bằng một số hash cố định không phù hợp.

Giải pháp thường dùng:

- Dùng `record`/`final class` với những trường **thực sự immutable**.
- Dùng khóa là một định danh ổn định như mã ID không thay đổi, không dùng trạng thái vận hành.
- Nếu buộc thay đổi thông tin tham gia equality, **remove entry trước khi đổi rồi insert lại** theo quy trình kiểm soát phù hợp.
- Không để một `List`/`Set` mutable nằm trong thành phần khóa nếu equality/hash phụ thuộc nội dung collection đó.

### 5.2. `final` reference chưa chắc là khóa bất biến

```java
record TagsKey(List<String> tags) {}

List<String> tags = new ArrayList<>();
tags.add("red");

TagsKey key = new TagsKey(tags);
Set<TagsKey> set = new HashSet<>();
set.add(key);

tags.add("blue"); // Thành phần record là final, nhưng List vẫn mutable.
```

Record ngăn gán lại trường `tags`, **không ngăn sửa đối tượng `List` mà nó trỏ tới**. Vì `List.equals` và `List.hashCode` phụ thuộc phần tử, thay đổi nội dung có thể làm mã băm của record thay đổi. Khi thiết kế khóa bất biến, cần sao chép phòng vệ, ví dụ `List.copyOf(tags)` (Java 10+) và kiểm tra phần tử bên trong có mutable hay không.

## 6. Mẫu lỗi với mảng và record

Mảng Java có semantics khác `List`:

```java
byte[] first = {1, 2, 3};
byte[] second = {1, 2, 3};

System.out.println(first == second);       // false
System.out.println(first.equals(second));  // false
System.out.println(Arrays.equals(first, second)); // true
```

Mảng không override `Object.equals` để so sánh từng phần tử. Vì vậy:

```java
record Payload(byte[] content) {}

Payload a = new Payload(new byte[] {1, 2});
Payload b = new Payload(new byte[] {1, 2});

System.out.println(a.equals(b)); // false: thành phần mảng dùng equality của mảng.
```

Record tự sinh `equals` và `hashCode`, nhưng với thành phần kiểu mảng, nó **không tự biến mọi mảng thành so sánh nội dung sâu**. Đây là mẫu lỗi quan trọng trong key của map, deduplication và cache.

### 6.1. Nếu ý định là equality theo nội dung mảng

Một value object có thể dùng:

```java
import java.util.Arrays;
import java.util.Objects;

final class ByteKey {
    private final byte[] data;

    ByteKey(byte[] data) {
        this.data = Objects.requireNonNull(data).clone();
    }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof ByteKey other
                && Arrays.equals(data, other.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

Việc `clone()` ở constructor ngăn caller thay đổi mảng bên trong sau khi tạo khóa; không expose mảng thật qua getter nếu muốn giữ bất biến. Với mảng lồng nhau, xem `Arrays.deepEquals`/`deepHashCode` khi chúng phù hợp semantics và loại dữ liệu.

### 6.2. Đừng dùng equality theo nội dung nếu nghiệp vụ cần identity

Không phải mọi đối tượng phải override `equals`. Ví dụ entity có trạng thái vòng đời phức tạp, handle tài nguyên hoặc một instance điều khiển riêng có thể cần identity semantics. Điều cần thiết là **chọn quan hệ đúng với nghiệp vụ và dùng nhất quán**.

Nếu một khóa phải xác định duy nhất thực thể qua ID, có thể dùng một object ID bất biến thay vì gộp toàn bộ trường entity đang thay đổi.

## 7. Comparator là hợp đồng về thứ tự, không chỉ hàm trả số âm/dương

`Comparator<T>` cho phép xác định thứ tự giữa hai giá trị. Kết quả so sánh có ba ý nghĩa:

- `compare(a, b) < 0`: a đứng trước b.
- `compare(a, b) == 0`: a tương đương b **theo comparator**.
- `compare(a, b) > 0`: a đứng sau b.

**Giá trị tuyệt đối không phải khoảng cách**. API chỉ yêu cầu dấu âm, bằng 0 hoặc dấu dương theo hợp đồng; không được suy “-10 nghĩa là khác 10 bậc”.

### 7.1. Ba tính chất quan trọng

Với một comparator nhất quán trên miền phần tử mà nó tuyên bố hỗ trợ:

1. **Đối dấu:** `sgn(compare(x, y)) == -sgn(compare(y, x))`.
2. **Bắc cầu:** nếu `compare(x, y) > 0` và `compare(y, z) > 0` thì `compare(x, z) > 0`.
3. **Tính tương thích của lớp so sánh bằng 0:** nếu `compare(x, y) == 0` thì với mọi z hợp lệ, `sgn(compare(x, z)) == sgn(compare(y, z))`.

Trong các công thức này, `sgn` nhận `-1`, `0` hoặc `1` theo dấu của kết quả. Hợp đồng còn quy định hành vi ngoại lệ phải nhất quán theo chiều so sánh.

### 7.2. Một comparator không hợp lệ có thể làm thứ tự phụ thuộc đường so sánh

```java
// Chỉ minh họa ba giá trị 0, 1, 2.
Comparator<Integer> cyclic = (a, b) -> {
    if (a.equals(b)) {
        return 0;
    }
    if ((a == 0 && b == 1)
            || (a == 1 && b == 2)
            || (a == 2 && b == 0)) {
        return -1;
    }
    return 1;
};
```

Ta có:

```text
0 < 1
1 < 2
nhưng 2 < 0
```

Đây là một chu trình thứ tự, vi phạm tính bắc cầu. Một số thuật toán sắp xếp trong Java có thể phát hiện vi phạm comparator và ném `IllegalArgumentException`, nhưng **không có bảo đảm mọi input hoặc mọi lần chạy đều phát hiện**. Kể cả khi không ném ngoại lệ, thứ tự thu được có thể không có ý nghĩa nhất quán.

**Không dùng “sort chạy được” làm bằng chứng comparator đúng hợp đồng.**

## 8. Mẫu lỗi kinh điển: dùng phép trừ để so sánh số nguyên

Sai:

```java
Comparator<Integer> broken = (a, b) -> a - b;
```

Nó có thể tràn `int`:

```text
a = Integer.MAX_VALUE =  2_147_483_647
b = -1

a - b theo toán học = 2_147_483_648
a - b theo Java int = -2_147_483_648  (tràn)
```

`a` rõ ràng lớn hơn `b`, nhưng comparator trả giá trị âm, tức xếp `a` trước `b`. Đây là lỗi thật khi miền giá trị có thể chạm biên `int`.

Đúng:

```java
Comparator<Integer> safe = Integer::compare;
```

Hoặc đối với object:

```java
record Job(String id, int priority) {}

Comparator<Job> byPriority =
        Comparator.comparingInt(Job::priority);
```

`Integer.compare` và `Comparator.comparingInt` không tự lấy hiệu có thể tràn theo cách trên.

### 8.1. Cần cẩn thận cả khi so sánh `long`

Sai:

```java
Comparator<Long> brokenLong =
        (a, b) -> (int) (a - b);
```

Phép trừ `long` có thể tràn; ép về `int` còn có thể mất thông tin dấu. Dùng `Long.compare(a, b)` hoặc `Comparator.comparingLong` thay thế.

### 8.2. Không dùng biểu thức boolean để tạo comparator ba mức

Sai về khái niệm:

```java
Comparator<Integer> broken =
        (a, b) -> a > b ? 1 : 0;
```

Với `a < b`, kết quả lại là 0, khiến các phần tử khác nhau bị coi tương đương; còn phép so sánh ngược có thể trả 1, phá đối dấu. Comparator phải trả cả âm/0/dương một cách nhất quán.

## 9. Tương đương theo comparator khác với `equals`

Một comparator **được khuyến nghị mạnh mẽ** nên nhất quán với `equals` khi dùng cho những collection có hợp đồng Set/Map; tuy nhiên API `Comparator` **không yêu cầu trong mọi trường hợp** rằng hai đối tượng có `compare == 0` thì `equals == true`.

Sự **nhất quán với equals** được diễn đạt:

```text
compare(x, y) == 0  ⇔  x.equals(y) == true
```

Nếu điều này không đúng, một cấu trúc sắp xếp vẫn có thể dùng comparator để duy trì thứ tự, nhưng collection kiểu `TreeSet`/`TreeMap` có thể hành xử trái với kỳ vọng về equality của `Set`/`Map` theo `equals`.

### 9.1. Ví dụ: `TreeSet` chỉ so sánh tuổi

```java
record Person(String id, int age) {}

Comparator<Person> byAgeOnly =
        Comparator.comparingInt(Person::age);

Set<Person> people = new TreeSet<>(byAgeOnly);
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

System.out.println(people.size()); // 1
```

Hai record khác nhau vì `id` khác nhau, nên `equals` trả false. Nhưng comparator chỉ nhìn tuổi, trả 0 và `TreeSet` coi người thứ hai tương đương với người thứ nhất.

Điều này không phải “TreeSet bị lỗi”: nó làm đúng với comparator đã cung cấp. **Sai ở chỗ chọn một thứ tự không phù hợp ý định deduplication của dữ liệu.**

### 9.2. Comparator tie-breaker

Nếu muốn phân biệt `Person` dựa trên cả `age` và `id`, có thể viết:

```java
Comparator<Person> byAgeThenId =
        Comparator.comparingInt(Person::age)
                  .thenComparing(Person::id);

Set<Person> people = new TreeSet<>(byAgeThenId);
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

System.out.println(people.size()); // 2
```

Với kiểu `record Person(String id, int age)` và trường `id` khác null, comparator này trả 0 đúng khi cả `age` và `id` bằng nhau, tương thích với equality mặc định của record.

**Cẩn trọng:** nếu `Person` còn thêm trường `name` nhưng comparator không xét `name`, tính nhất quán với record `equals` có thể mất. Nếu nghiệp vụ xác định hai người bằng nhau chỉ theo `id`, cần thiết kế `equals` và comparator dựa trên cùng **định danh ổn định**, không tự động lấy toàn bộ trường.

### 9.3. Comparator dùng để sắp xếp list không nhất thiết đồng nhất với equality

```java
List<Person> people = new ArrayList<>();
people.add(new Person("U1", 30));
people.add(new Person("U2", 30));

people.sort(Comparator.comparingInt(Person::age));
System.out.println(people.size()); // 2
```

`List.sort` sắp xếp nhưng **không loại phần tử có comparator trả 0**. Vì vậy comparator chỉ theo tuổi có thể phù hợp để **sắp xếp danh sách theo nhóm tuổi**, nhưng không phù hợp để làm tiêu chí **duy nhất** của `TreeSet` nếu muốn giữ mọi người.

## 10. `BigDecimal`: một phản ví dụ thực tế cho TreeSet và HashSet

`BigDecimal` có quan hệ giữa `compareTo` và `equals` rất đáng chú ý:

```java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
```

`BigDecimal.compareTo` so sánh giá trị số, còn `BigDecimal.equals` cũng xét **scale**. `2.0` và `2.00` có cùng giá trị số học nhưng biểu diễn scale khác.

Do đó:

```java
Set<BigDecimal> hashed = new HashSet<>();
hashed.add(new BigDecimal("2.0"));
hashed.add(new BigDecimal("2.00"));

Set<BigDecimal> sorted = new TreeSet<>();
sorted.add(new BigDecimal("2.0"));
sorted.add(new BigDecimal("2.00"));

System.out.println(hashed.size()); // 2
System.out.println(sorted.size()); // 1
```

Đây là **hành vi có thể giải thích từ hợp đồng**, không phải một bug trong thư viện.

### 10.1. Vì sao cần quyết định semantics của miền nghiệp vụ?

Nếu hệ thống tính tiền coi `2.0` và `2.00` là cùng lượng tiền, có thể cần chuẩn hóa theo scale được quy định, chẳng hạn một scale cố định trước khi tạo khóa. Nếu hệ thống cần bảo toàn **độ chính xác khai báo hoặc scale**, không nên tùy tiện loại bỏ thông tin đó.

Không nên chọn `stripTrailingZeros()` hoặc `setScale` một cách máy móc khi chưa rõ yêu cầu; trong xử lý tài chính, scale, rounding mode và ranh giới nghiệp vụ là một phần hợp đồng dữ liệu.

### 10.2. `Comparable` và `Comparator` đều cần hợp đồng thứ tự

`Comparable<T>.compareTo` định nghĩa **thứ tự tự nhiên** của kiểu. `Comparator<T>.compare` là thứ tự bên ngoài có thể chọn theo mục đích. Cả hai cần các tính chất nhất quán về dấu và bắc cầu; tính nhất quán với `equals` được khuyến nghị nhưng không bắt buộc cho mọi kiểu, như `BigDecimal` minh họa.

Khi tạo `TreeSet`/`TreeMap` không truyền comparator, collection dùng thứ tự tự nhiên của phần tử/khóa nếu phù hợp. Nếu truyền comparator, collection dùng comparator đó để xác định thứ tự và mức tương đương.

## 11. Mỗi collection dùng equality hoặc ordering như thế nào?

| Collection / thao tác | Cơ chế chính | Hệ quả |
| --- | --- | --- |
| `HashSet` | `hashCode` và `equals` | Vi phạm hợp đồng hash/equality có thể làm tra cứu hoặc khử trùng lặp sai |
| `HashMap<K,V>` | `hashCode` và `equals` của **khóa** | Khóa mutable làm `get`/`remove` không ổn định |
| `LinkedHashSet` | Tương tự hash-based set, có thứ tự lặp theo chính sách của lớp | Giữ thứ tự không làm hết yêu cầu `hashCode` |
| `TreeSet` | `Comparator` hoặc `Comparable` | `compare == 0` được coi tương đương, phần tử thứ hai có thể không được thêm |
| `TreeMap<K,V>` | `Comparator` hoặc `Comparable` của **khóa** | `put` với khóa so sánh bằng 0 có thể thay giá trị của entry trước |
| `ArrayList.contains` | Quan hệ `equals` | Không có hợp đồng hash trong tra cứu này |
| `List.sort` / `Collections.sort` | `Comparator` hoặc `Comparable` | Sắp xếp **không loại** các phần tử tương đương |
| `PriorityQueue` | Thứ tự ưu tiên theo comparator/tự nhiên | Không coi `compare == 0` là yêu cầu khử trùng lặp |
| `IdentityHashMap` | So sánh khóa theo **danh tính tham chiếu** | Khác `HashMap` thông thường, không dùng equality theo giá trị cho key |

### 11.1. Một ví dụ TreeMap thay giá trị

```java
Map<String, Integer> lookup =
        new TreeMap<>(String.CASE_INSENSITIVE_ORDER);

lookup.put("Admin", 1);
lookup.put("ADMIN", 2);

System.out.println(lookup.size());       // 1
System.out.println(lookup.get("admin")); // 2
```

`String.equals` phân biệt chữ hoa/chữ thường, còn `String.CASE_INSENSITIVE_ORDER` coi các chuỗi này tương đương theo phép so sánh. `TreeMap` dùng comparator để nhận biết khóa tương đương.

Nếu hệ thống yêu cầu tên tài khoản phân biệt chữ hoa/chữ thường, comparator này có thể dẫn tới **mất thông tin hoặc ghi đè cấu hình**. Nếu yêu cầu đúng là không phân biệt chữ hoa/chữ thường, cần chính sách canonicalization rõ ràng và nhất quán giữa lưu trữ, truy vấn, database và phân quyền.

### 11.2. Null và collection không có một quy tắc chung

- `HashMap` thông thường cho phép một khóa `null` và giá trị `null`.
- `TreeMap` với thứ tự tự nhiên thường không chấp nhận khóa `null`; comparator tùy biến có thể hỗ trợ `null` nếu được thiết kế đúng.
- `Comparator.nullsFirst(...)` và `Comparator.nullsLast(...)` tạo comparator có chính sách rõ cho giá trị `null`.
- `Object.equals(null)` phải trả false với receiver khác null; còn gọi phương thức trên tham chiếu `null` sẽ gây NPE.

Ví dụ:

```java
Comparator<String> names =
        Comparator.nullsFirst(String.CASE_INSENSITIVE_ORDER);
```

Nó đặt `null` trước chuỗi khác null, rồi so sánh chuỗi không phân biệt chữ hoa/thường. Tuy nhiên, so sánh bằng 0 vẫn có thể không nhất quán với `String.equals`; null-safe **không đồng nghĩa equals-consistent**.

## 12. Mutable comparator và các khóa sắp xếp không ổn định

Với `TreeSet` hoặc `TreeMap`, không chỉ khóa cần phù hợp hợp đồng: **thứ tự do comparator xác định phải ổn định khi phần tử/khóa đang nằm trong collection**.

```java
final class Task {
    int rank;
    final String id;

    Task(String id, int rank) {
        this.id = id;
        this.rank = rank;
    }
}

Comparator<Task> byRank = Comparator.comparingInt(t -> t.rank);
TreeSet<Task> queue = new TreeSet<>(byRank);

Task task = new Task("T1", 10);
queue.add(task);

task.rank = 5; // Thay đổi khóa sắp xếp khi đang ở trong TreeSet.
```

Cây sắp xếp **không tự tái cân bằng theo giá trị mới** khi field của object thay đổi. Một số thao tác tìm, xóa hoặc truy vấn phạm vi có thể cho kết quả bất ngờ.

Tương tự, comparator phụ thuộc vào **thời gian hiện tại**, trạng thái toàn cục thay đổi hoặc cấu hình mutable có thể phá thứ tự đã dùng khi xây cây.

Giải pháp: dùng khóa sắp xếp bất biến hoặc loại phần tử khỏi collection **trước khi** thay đổi tiêu chí, sau đó thêm lại. Với bài toán hàng đợi ưu tiên cập nhật liên tục, có thể cần thiết kế cấu trúc dữ liệu hỗ trợ cập nhật ưu tiên, thay vì sửa đối tượng ngay trong collection rồi kỳ vọng thứ tự tự động cập nhật.

## 13. Các mẫu lỗi phân tích tĩnh thường phát hiện được

Một bộ phân tích nguồn/bytecode có thể nhận diện nhiều pattern mà không cần chứng minh mọi tính chất logic. Ví dụ:

| Mẫu đáng ngờ | Vì sao cảnh báo? | Điều cần xác minh |
| --- | --- | --- |
| Override `equals` nhưng không override `hashCode` | Có nguy cơ phá hợp đồng băm | Lớp cha có implementation phù hợp không? Lớp có chủ ý identity equality không? |
| `equals` trả `true` cho kiểu không tương thích hoặc luôn `false` | Có thể phá phản xạ/đối xứng | Kiểm tra đường đi và hợp đồng kiểu |
| `equals` dùng trường A, `hashCode` dùng trường B | Hai đối tượng bằng nhau có thể hash khác | Có invariant nào buộc quan hệ giữa A/B không? |
| Comparator trả `a - b` trên `int` | Có thể overflow và đảo dấu | Miền giá trị có bị giới hạn đủ chặt không? |
| Comparator chỉ trả 0 và 1 | Có thể phá đối dấu, coi phần tử khác nhau tương đương | Kiểm tra tất cả trường hợp a/b |
| `compareTo` không nhất quán với `equals` | Sorted collection có semantics khác hash collection | Là lựa chọn có chủ ý, được tài liệu hóa hay lỗi nghiệp vụ? |
| Đối tượng mutable được dùng làm key | Hash/order có thể thay đổi | Trường tham gia equality/ordering có thực sự bị sửa không? |
| Record chứa array | Equality tự sinh dùng identity của mảng | Nghiệp vụ muốn identity hay so sánh nội dung? |
| Comparator bỏ trường phân biệt identity | `TreeSet` có thể “mất” phần tử | Có cần tie-breaker không? |
| `equals` bị overload chứ không override | `Object.equals(Object)` vẫn được dùng trong collection | Signature có đúng `equals(Object)` và có `@Override` không? |

### 13.1. Sai rất dễ bỏ qua: overload `equals`

```java
final class OrderId {
    final String value;

    OrderId(String value) {
        this.value = value;
    }

    public boolean equals(OrderId other) {  // Overload, không override.
        return other != null && value.equals(other.value);
    }
}
```

`equals(OrderId)` là phương thức khác với `Object.equals(Object)`. Collection và nhiều API so sánh đối tượng có thể gọi `equals(Object)` được kế thừa, nên hai object có cùng `value` vẫn không được coi bằng nhau.

Sửa:

```java
@Override
public boolean equals(Object obj) {
    return obj instanceof OrderId other
            && value.equals(other.value);
}

@Override
public int hashCode() {
    return value.hashCode();
}
```

`@Override` hữu ích: nếu vô ý viết `equals(OrderId)` với `@Override`, `javac` sẽ báo lỗi. Nhưng `@Override` chỉ xác nhận signature override hợp lệ, không tự chứng minh phần thân đúng năm tính chất hợp đồng.

### 13.2. Vì sao static analyzer không thể kết luận mọi trường hợp?

Một pattern như `return a.rank - b.rank` thường đáng cảnh báo vì có thể overflow. Nhưng nếu nghiệp vụ và code đảm bảo `rank` luôn nằm trong `[0, 10]`, phép trừ này không tràn; cảnh báo có thể là *false positive* nếu tool không biết tiền điều kiện.

Ngược lại, phương thức `equals` gọi nhiều helper, dùng alias, reflection hoặc trạng thái bên ngoài có thể vi phạm đối xứng/bắc cầu theo cách **không có một mẫu cú pháp đơn giản nào** bắt được. Không có cảnh báo không chứng minh hợp đồng đúng trên mọi đầu vào.

## 14. Sửa `equals` và `hashCode` theo cách ổn định

### 14.1. Ưu tiên một mô hình giá trị rõ ràng

Với kiểu dữ liệu chỉ chứa thành phần immutable:

```java
record MoneyKey(String currency, long minorUnits) {}
```

Record tự tạo `equals`/`hashCode` nhất quán dựa trên các thành phần. Nếu `currency` được chuẩn hóa và đối tượng không có nội dung mutable được chia sẻ, kiểu này phù hợp làm key.

Nhưng việc record dùng toàn bộ thành phần để so sánh có thể **không phù hợp** với entity mà nghiệp vụ định danh chỉ theo `id`. Quyết định trường tham gia equality là một phần của mô hình miền.

### 14.2. Class tự viết: cùng tập trường cho `equals` và `hashCode`

```java
import java.util.Objects;

final class RateKey {
    private final String currency;
    private final int year;

    RateKey(String currency, int year) {
        this.currency = Objects.requireNonNull(currency);
        this.year = year;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof RateKey other)) {
            return false;
        }
        return year == other.year
                && currency.equals(other.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(currency, year);
    }
}
```

Hai giá trị bằng nhau có cả `currency` và `year` tương đương, nên `Objects.hash` tạo cùng hash. Không bắt buộc `hashCode` phải dùng `Objects.hash`; các cách hash khác có thể hợp lệ nếu tuân thủ hợp đồng.

### 14.3. Tránh phụ thuộc dữ liệu biến đổi hoặc môi trường

```java
@Override
public int hashCode() {
    return (int) System.nanoTime(); // Sai: không nhất quán qua các lần gọi.
}
```

Mã băm biến đổi ngay cả khi dữ liệu equality không đổi, phá hợp đồng. Tương tự, một comparator phụ thuộc ngẫu nhiên hoặc thời gian có thể trả các thứ tự trái ngược nhau cho cùng một cặp.

Nếu cần phân phối thứ tự ngẫu nhiên hoặc thay đổi ưu tiên, hãy tính **khóa tĩnh cho một phiên xử lý** và dùng khóa đó làm tiêu chí so sánh, thay vì để comparator trả kết quả ngẫu nhiên trên mỗi lần gọi.

## 15. Thiết kế comparator phù hợp với yêu cầu nghiệp vụ

Có ba câu hỏi cần đặt trước khi viết:

1. **Sắp xếp theo tiêu chí nào?** Ví dụ thời điểm tạo, mức ưu tiên, tên hiển thị.
2. **Hai đối tượng nào cần được xem là cùng một phần tử trong sorted set/map?** Chỉ cùng thứ tự ưu tiên hay thật sự cùng định danh?
3. **Giá trị có thay đổi khi nằm trong collection không?** Thứ tự phải ổn định trong thời gian sử dụng.

### 15.1. Sắp xếp với tie-breaker

```java
record WorkItem(String id, int priority, long createdAt) {}

Comparator<WorkItem> byPriorityThenTimeThenId =
        Comparator.comparingInt(WorkItem::priority)
                  .thenComparingLong(WorkItem::createdAt)
                  .thenComparing(WorkItem::id);
```

Với record này và `id` khác null, comparator trả 0 khi ba thành phần đều giống nhau, tương thích với equality tự sinh. Nếu nghiệp vụ cho phép hai `WorkItem` khác nhau có cùng `id` nhưng khác `priority`, tính nhất quán vẫn dựa trên **toàn bộ ba thành phần** của record.

Nếu cần sắp xếp ưu tiên cao trước, có thể dùng:

```java
Comparator<WorkItem> highPriorityFirst =
        Comparator.comparingInt(WorkItem::priority)
                  .reversed()
                  .thenComparing(WorkItem::id)
                  .thenComparingLong(WorkItem::createdAt);
```

Lưu ý `reversed()` chỉ đảo chiều **phần comparator trước đó** theo cấu trúc chuỗi gọi ở đây. Kiểm tra yêu cầu thứ tự và tie-breaker trong test, đừng sửa phỏng đoán.

### 15.2. Trường nullable cần chính sách rõ

```java
record Product(String sku, String displayName) {}

Comparator<Product> byDisplayName =
        Comparator.comparing(
                Product::displayName,
                Comparator.nullsLast(String::compareTo)
        ).thenComparing(Product::sku);
```

Ví dụ cho phép `displayName == null`, nhưng `sku` phải khác null để comparator thứ cấp hoạt động. Nếu `sku` cũng nullable, cần bổ sung comparator thích hợp. Với `TreeSet`, hãy xác định sự tương đương theo comparator đã phù hợp với mục tiêu dedup hay chưa.

### 15.3. Comparator không phải validator

Một comparator đúng hợp đồng không chứng minh trường `price` hợp lệ, email đã chuẩn hóa hay người dùng có quyền. Đừng dùng việc collection sắp xếp được như bằng chứng các đối tượng đáp ứng hợp đồng nghiệp vụ khác.

## 16. Kiểm thử hợp đồng bằng JUnit

Phân tích tĩnh phát hiện pattern tốt, nhưng các tính chất **đối xứng, bắc cầu, cùng hash** có thể được kiểm tra bổ sung bằng test, nhất là với type domain quan trọng.

### 16.1. Test `equals` và `hashCode`

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

class CustomerIdTest {

    record CustomerId(String value) {}

    @Test
    void equalityHashAndSetMembership() {
        CustomerId a = new CustomerId("C-1");
        CustomerId b = new CustomerId("C-1");
        CustomerId c = new CustomerId("C-2");

        assertNotSame(a, b);
        assertEquals(a, a);        // Phản xạ
        assertEquals(a, b);
        assertEquals(b, a);        // Đối xứng trên mẫu
        assertNotEquals(a, c);
        assertNotEquals(a, null);
        assertEquals(a.hashCode(), b.hashCode());

        Set<CustomerId> values = new HashSet<>();
        values.add(a);
        assertTrue(values.contains(b));
    }
}
```

Test này hữu ích, nhưng **không phải chứng minh trên tất cả giá trị có thể có**. Cần thêm bộ mẫu biên, subclass (nếu cho phép kế thừa), các đối tượng có field nullable và các trạng thái mutable nếu lớp có những yếu tố này.

### 16.2. Test luật comparator theo bộ mẫu hữu hạn

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Comparator;
import java.util.List;
import org.junit.jupiter.api.Test;

class ComparatorContractTest {

    record Item(String id, int rank) {}

    @Test
    void comparatorLawsOnRepresentativeItems() {
        Comparator<Item> cmp =
                Comparator.comparingInt(Item::rank)
                          .thenComparing(Item::id);

        List<Item> values = List.of(
                new Item("A", Integer.MIN_VALUE),
                new Item("B", 0),
                new Item("C", Integer.MAX_VALUE),
                new Item("A", Integer.MIN_VALUE)
        );

        for (Item a : values) {
            for (Item b : values) {
                int ab = Integer.signum(cmp.compare(a, b));
                int ba = Integer.signum(cmp.compare(b, a));

                assertEquals(-ab, ba);
                assertEquals(a.equals(b), ab == 0);

                for (Item c : values) {
                    int bc = Integer.signum(cmp.compare(b, c));
                    int ac = Integer.signum(cmp.compare(a, c));

                    if (ab > 0 && bc > 0) {
                        assertTrue(ac > 0);
                    }
                    if (ab == 0) {
                        assertEquals(
                                Integer.signum(cmp.compare(a, c)),
                                Integer.signum(cmp.compare(b, c))
                        );
                    }
                }
            }
        }
    }
}
```

**Tại sao dùng `Integer.signum`?** Vì comparator có thể trả bất kỳ số nguyên âm/dương, không nhất thiết -1 hoặc 1. Dùng `-cmp.compare(a,b)` trực tiếp để kiểm tra đối dấu có thể tự bị overflow khi kết quả là `Integer.MIN_VALUE`.

Trong project lớn, có thể dùng **property-based testing** để sinh thêm giá trị biên và tổ hợp ngẫu nhiên. Tuy nhiên, ngay cả hàng nghìn mẫu cũng không thay thế được một chứng minh tổng quát với dữ liệu và logic vô hạn.

### 16.3. Test trực tiếp hành vi collection

```java
record Person(String id, int age) {}

Set<Person> byHash = new HashSet<>();
Set<Person> byAge = new TreeSet<>(
        Comparator.comparingInt(Person::age)
);

Person a = new Person("A", 25);
Person b = new Person("B", 25);

byHash.add(a);
byHash.add(b);

byAge.add(a);
byAge.add(b);

assertEquals(2, byHash.size());
assertEquals(1, byAge.size());
```

Đây là một test diễn tả **sự khác nhau được chủ ý tạo ra** giữa hash equality và comparator equivalence. Nếu nghiệp vụ yêu cầu cả hai set chứa 2 người, test thứ hai sẽ cho thấy cần thay comparator.

## 17. Đọc cảnh báo của static analyzer: từ rule tới đường lỗi thực

Một cảnh báo như “equals/hashCode inconsistent” thường dựa trên một pattern có rủi ro, nhưng mức tin cậy phụ thuộc code và rule.

### 17.1. Cách xử lý có hệ thống

1. **Xác định rule** đang kiểm tra `equals`, `hashCode`, `compareTo`, comparator hay collection usage.
2. **Đọc implementation thật** (kể cả phương thức kế thừa, mã sinh, record hoặc Lombok nếu có).
3. **Phát biểu hợp đồng** cần giữ: tương đương giá trị, cùng hash, thứ tự, uniqueness.
4. **Xây cặp hoặc bộ ba phản ví dụ**: hai object bằng nhau nhưng hash khác, ba giá trị phá bắc cầu, hai khóa comparator trả 0 dù cần phân biệt.
5. **Xác định collection được dùng**: `HashSet`, `TreeSet`, `HashMap`, `TreeMap` hay chỉ `List.sort`.
6. **Xem dữ liệu có mutable không**: field, array, collection component, comparator state.
7. **Kiểm tra giả định miền giá trị**: phép trừ có thực sự overflow được không? ID có luôn non-null không?
8. **Sửa nguyên nhân hoặc ghi false positive có bằng chứng**; suppress hẹp theo rule nếu cần.
9. **Thêm test cho hợp đồng và hành vi collection**, chạy lại analyzer, review tác động tới API.
10. **Ghi rule, phiên bản công cụ và phạm vi phân tích** trong kết quả CI/PR.

### 17.2. Phân biệt ba mức thông tin

| Mức kết luận | Ví dụ | Nên làm gì? |
| --- | --- | --- |
| **Lỗi tái hiện được** | `TreeSet` giảm từ 2 xuống 1 vì comparator chỉ xét age, trái yêu cầu giữ 2 người | Sửa comparator và thêm regression test |
| **Cảnh báo tiềm năng** | Analyzer thấy `a - b` nhưng chưa biết giới hạn của a,b | Xác nhận miền giá trị; nếu không có giới hạn an toàn, đổi sang `Integer.compare` |
| **False positive có căn cứ** | Analyzer tưởng thiếu `hashCode` nhưng lớp kế thừa một implementation nhất quán và được dùng có kiểm soát | Ghi bằng chứng về hợp đồng và lý do suppression nếu phù hợp |

**Cẩn trọng:** triển khai `equals` trong subclass có thể phá hợp đồng của superclass dù mỗi method nhìn riêng có vẻ hợp lệ; vì vậy, “đã có đủ hai method” vẫn chưa bảo đảm đúng.

## 18. Những gì một rule thường không chứng minh được

Phân tích tĩnh có thể kiểm tra những mẫu phổ biến, nhưng một số thuộc tính khó chứng minh tự động cho mọi Java program:

- **Đối xứng/bắc cầu tổng quát** khi `equals` đi qua nhiều lời gọi, cấu trúc đồ thị hoặc phụ thuộc trạng thái ngoài.
- **Miền giá trị bị giới hạn** qua validation liên phương thức, nên rule overflow có thể báo bảo thủ.
- **Alias và mutation** khi khóa được lưu trong collection hoặc thoát sang callback, thread khác.
- **Mô hình semantics của proxy/ORM** khi lớp được thay thế, có subclass động hoặc lazy-loaded state.
- **Đồng thời:** comparator phụ thuộc trạng thái có thể đổi giữa những lần so sánh; bộ phân tích đơn luồng chưa xét mọi interleaving.
- **Generated code:** các phương thức `equals`/`hashCode` có thể do record, Lombok hoặc công cụ khác tạo sau bước xử lý.
- **Khác biệt giữa nhu cầu nghiệp vụ và hợp đồng API:** comparator theo tuổi hợp lệ để `sort` nhưng sai để deduplicate theo người.

Không có cảnh báo không chứng minh toàn bộ các quan hệ này đã được bảo đảm. Ngược lại, false positive của một rule không đồng nghĩa các rule khác vô ích.

### 18.1. Với entity JPA/Hibernate, cần thêm thận trọng

Một entity có ID do database cấp sau khi lưu, proxy subclass, lazy fields hoặc trạng thái mutable. Nếu `equals`/`hashCode` dựa trên ID thay đổi từ null sang giá trị, đem entity vào `HashSet` **trước khi persist** có thể gây vấn đề. Nếu dùng `getClass`, proxy có thể tác động phép so sánh; nếu dùng `instanceof`, kế thừa có thể tạo vấn đề đối xứng/bắc cầu.

Không có một công thức equality cho mọi entity và mọi chiến lược ORM. Cần dựa vào **vòng đời ID, proxy, cấu trúc kế thừa, hợp đồng identity của framework và yêu cầu nghiệp vụ** thay vì sao chép máy móc một mẫu `equals` từ lớp Java thông thường.

## 19. Mối liên hệ với chất lượng, hiệu năng và bảo mật

Lỗi equality/ordering không chỉ là chuyện “sắp xếp hơi khác”:

- **Deduplication:** `TreeSet` bỏ mất phần tử hợp lệ vì comparator không đủ trường phân biệt.
- **Cache:** `HashMap` không tìm thấy khóa tương đương vì hash bất nhất, gây cache miss hoặc dữ liệu trùng.
- **Phân quyền:** nếu bảng ánh xạ role, tenant hoặc session dùng khóa có equality sai, logic chọn đối tượng có thể trái với chính sách; phải phân tích đường dữ liệu cụ thể trước khi gọi đó là lỗ hổng.
- **Tính tiền:** `BigDecimal` có scale khác nhau được xem là bằng nhau theo comparator nhưng khác theo `equals`, ảnh hưởng cách nhóm và kiểm tra trùng.
- **Hiệu năng:** mã băm kém phân bố làm tăng va chạm, còn comparator không nhất quán có thể khiến thuật toán sắp xếp gặp lỗi hoặc cho kết quả không đáng tin.

Một báo cáo bảo mật nên chỉ rõ **đường từ đầu vào đến tác động** và điều kiện khả thi, không tuyên bố một kiểu equality sai là lỗ hổng khai thác được nếu chưa có bằng chứng.

## 20. Đưa các rule vào IDE, build và CI

Trong hệ sinh thái Java, các công cụ như SpotBugs, PMD, SonarJava hoặc Error Prone có thể có rule về equality, hashCode và comparator. **Tên rule, mã cảnh báo, độ nhạy và phạm vi thay đổi theo công cụ và phiên bản**, nên không nên suy đoán rằng một công cụ luôn có một rule ID cụ thể hay có thể chứng minh toàn bộ hợp đồng.

### 20.1. IDE

Khi IDE báo “equals overrides but hashCode missing” hoặc nghi ngờ comparator:

- Dùng điều hướng tới implementation, superclass và nơi lớp được dùng làm khóa.
- Kiểm tra xem `equals(Object)` thực sự override hay chỉ overload.
- Tạo test với hai instance bằng nhau, giá trị biên `Integer.MIN_VALUE/MAX_VALUE` và collection tương ứng.
- Nếu chọn sửa bằng record hoặc thêm tie-breaker, đánh giá ảnh hưởng tới dữ liệu đã lưu, API và semantics của hệ thống.

### 20.2. Build

Ví dụ với Maven:

```bash
mvn -B clean verify
```

Lệnh này chỉ chạy các plugin và goal đã được cấu hình hoặc ràng buộc vào lifecycle; nó **không tự động bật mọi analyzer**. Công cụ đọc bytecode cần có `.class` sau biên dịch. Plugin source analysis có yêu cầu riêng về classpath, JDK và rule profile.

Tương tự với Gradle, một task chỉ có tác dụng khi được khai báo và **thật sự được gọi** trong pipeline.

### 20.3. CI và chiến lược ưu tiên

Một chính sách thực dụng:

- **Chặn lỗi tái hiện được** ảnh hưởng dữ liệu, tra cứu, dedup hoặc hành vi nghiệp vụ.
- **Ưu tiên cao cho vi phạm hash/equals trên kiểu khóa dùng rộng rãi** và comparator có thể overflow trên dữ liệu không giới hạn.
- **Điều tra cảnh báo theo miền thực tế** để tránh sửa sai những comparator cố ý nhóm nhiều giá trị trong `List.sort`.
- **Theo dõi suppression** có lý do rõ, không tắt cả nhóm bug-pattern chỉ vì một false positive.
- **Lưu bằng chứng trong PR:** rule ID, phiên bản analyzer, test regression, phương thức và collection bị ảnh hưởng.

Không biến “CI xanh” thành tuyên bố “toàn bộ hợp đồng collection đã được chứng minh đúng”. CI là cách tự động hóa bằng chứng và kiểm soát rủi ro trong phạm vi đã cấu hình.

## 21. Bài tập tự kiểm tra

### Bài 1 — Lỗi quên `hashCode`

```java
class Tag {
    final String name;
    Tag(String name) { this.name = name; }

    @Override
    public boolean equals(Object obj) {
        return obj instanceof Tag other
                && name.equals(other.name);
    }
}
```

**Hỏi:** vấn đề ở đâu? Một `HashSet<Tag>` có thể gặp hiện tượng gì?

**Đáp án:** lớp override `equals` nhưng giữ `Object.hashCode`. Hai đối tượng cùng `name` có thể bằng nhau nhưng có hash khác, vi phạm hợp đồng; `HashSet` có thể không nhận diện trùng hoặc tra cứu không tìm được phần tử. Sửa `hashCode` dựa trên `name` hoặc dùng kiểu giá trị bất biến thích hợp.

### Bài 2 — Hash trùng có chứng minh equality không?

Cho hai đối tượng `a` và `b` với `a.hashCode() == b.hashCode()`.

**Hỏi:** có kết luận `a.equals(b)` là `true` không?

**Đáp án:** không. Collision hợp lệ; hash bằng nhau không kéo theo equals bằng nhau. Chỉ chiều `equals ⇒ hashCode bằng nhau` là bắt buộc.

### Bài 3 — Phép trừ trong comparator

```java
Comparator<Integer> comparator = (a, b) -> a - b;
```

**Hỏi:** với `a = Integer.MAX_VALUE` và `b = -1`, kết quả mang dấu gì? Sửa thế nào?

**Đáp án:** phép trừ `int` tràn thành số âm, xếp a trước b sai. Dùng `Integer.compare(a, b)`.

### Bài 4 — Mất phần tử trong `TreeSet`

```java
record Person(String id, int age) {}

Set<Person> values = new TreeSet<>(
        Comparator.comparingInt(Person::age)
);
values.add(new Person("A", 20));
values.add(new Person("B", 20));
```

**Hỏi:** `values.size()` là bao nhiêu? Nếu cần giữ hai người thì sửa thế nào?

**Đáp án:** size là 1 vì comparator trả 0 khi tuổi bằng nhau. Dùng tie-breaker như `thenComparing(Person::id)` nếu tiêu chí định danh phù hợp và `id` non-null, hoặc dùng `HashSet` nếu cần dedup theo `equals`.

### Bài 5 — `BigDecimal`

```java
BigDecimal a = new BigDecimal("3.0");
BigDecimal b = new BigDecimal("3.00");
```

**Hỏi:** `a.compareTo(b)` và `a.equals(b)` khác nhau ra sao? `HashSet`/`TreeSet` chứa cả hai sẽ có kích thước nào?

**Đáp án:** `compareTo` trả 0, `equals` trả false vì khác scale. `HashSet` có 2 phần tử; `TreeSet` theo thứ tự tự nhiên có 1. Chọn semantics nhất quán với nghiệp vụ nếu muốn dùng chúng làm khóa.

### Bài 6 — Khóa mutable

Một khóa `MutableKey` được đưa vào `HashMap` khi `code = "A"`; sau đó `code` đổi thành `"B"`, trong khi cả equals/hashCode cùng dùng `code`.

**Hỏi:** hợp đồng hai method có đủ để bảo đảm map tìm được khóa không?

**Đáp án:** chưa. Map cần thuộc tính equality/hash liên quan đến khóa **ổn định khi nó nằm trong map**. Sau mutation, lookup có thể thất bại. Dùng khóa immutable hoặc remove trước mutation rồi insert lại theo quy trình được kiểm soát.

### Bài 7 — `record` với mảng

```java
record Blob(byte[] bytes) {}

Blob a = new Blob(new byte[] {1, 2});
Blob b = new Blob(new byte[] {1, 2});
```

**Hỏi:** `a.equals(b)` có mặc định trả true không? Làm sao so sánh nội dung?

**Đáp án:** không, vì thành phần mảng dùng identity equality. Nếu muốn equality theo nội dung, cần implementation `equals`/`hashCode` dùng `Arrays.equals`/`Arrays.hashCode` và sao chép phòng vệ để tránh mutation.

### Bài 8 — Overload `equals`

```java
boolean equals(MyClass other) { ... }
```

**Hỏi:** tại sao collection vẫn có thể dùng equality mặc định?

**Đáp án:** đây là overload, không override `equals(Object)`. Cần khai báo `@Override public boolean equals(Object obj)` với logic phù hợp và `hashCode` tương ứng.

### Bài 9 — Comparator không có bắc cầu

Một comparator tuyên bố `0 < 1`, `1 < 2`, nhưng `2 < 0`.

**Hỏi:** lỗi thuộc tính nào? Chạy sort một lần không ném ngoại lệ có chứng minh hợp lệ không?

**Đáp án:** vi phạm bắc cầu. Không; một vài đầu vào không làm lộ lỗi, nhưng comparator vẫn không định nghĩa thứ tự nhất quán. Cần sửa quan hệ so sánh chứ không dựa vào việc thuật toán tạm thời không báo.

### Bài 10 — Chọn collection theo mục đích

**Yêu cầu:** hệ thống cần (a) giữ mọi giao dịch khác ID nhưng có cùng số tiền; (b) hiển thị giao dịch theo số tiền tăng dần.

**Đáp án gợi ý:** dùng `List` để lưu đầy đủ giao dịch, rồi `sort` theo amount (và ID nếu cần thứ tự ổn định/hữu ích). Nếu cần collection sorted set, comparator phải có tie-breaker phân biệt các giao dịch mà nghiệp vụ xem là khác nhau; không dùng comparator chỉ theo amount để dedup khi muốn giữ đủ các giao dịch cùng tiền.

### Bài 11 — False positive từ miền đầu vào

Analyzer cảnh báo `return a.rank - b.rank` có thể overflow, nhưng cả hai rank được đảm bảo nằm trong `[0, 10]` bằng một invariant do service kiểm tra.

**Hỏi:** cảnh báo có thể là false positive không? Có nên giữ code cũ?

**Đáp án:** có thể là false positive **nếu invariant đúng trên mọi đường liên quan**. Tuy nhiên, `Integer.compare` vẫn thường rõ ý định, dễ duy trì và tránh phụ thuộc giới hạn ẩn; nếu cần suppress, ghi rõ bằng chứng invariant và phạm vi. Không đánh đồng “nghi là false positive” với “đã chứng minh an toàn”.

### Bài 12 — Hợp đồng nghiệp vụ quan trọng hơn việc hết cảnh báo

Một chương trình dùng `TreeMap<String, Role>` với comparator không phân biệt chữ hoa/chữ thường cho username. Rule comparator không báo gì.

**Hỏi:** có thể kết luận chính sách username và phân quyền luôn đúng không?

**Đáp án:** không. Comparator có thể đúng hợp đồng thứ tự nhưng không phù hợp chính sách định danh tài khoản; hai chuỗi khác nhau theo `String.equals` có thể trùng khóa theo comparator. Cần đặc tả username có phân biệt hoa/thường không, đồng bộ với database, authentication và authorization, rồi kiểm thử các trường hợp có thể va chạm.

## 22. Checklist kiểm tra hợp đồng trước khi merge

- [ ] Đã xác định equality của kiểu là **identity**, **giá trị** hay **định danh nghiệp vụ**.
- [ ] `equals(Object)` thực sự override, không chỉ overload; có `@Override` nếu cần.
- [ ] `equals` giữ **phản xạ, đối xứng, bắc cầu, nhất quán và khác null**.
- [ ] Hai object bằng nhau cho **cùng `hashCode`**; không nhầm hash collision với equality.
- [ ] Trường tham gia equality/hash có **ổn định** trong thời gian object được dùng làm khóa.
- [ ] Nếu có mảng hoặc mutable collection bên trong object, đã xử lý equality và sao chép phòng vệ phù hợp.
- [ ] Comparator giữ **đối dấu, bắc cầu, quy tắc compare==0** và không phụ thuộc trạng thái biến đổi không kiểm soát.
- [ ] Không dùng phép `a - b` có thể tràn để so sánh số nguyên.
- [ ] Đã xác định `compare == 0` có cùng ý nghĩa `equals` hay không; nếu khác, **đó là chủ ý có tài liệu**.
- [ ] Đã chọn đúng collection: hash-based, tree-based, list sort hay priority queue.
- [ ] Đã kiểm thử các trường hợp **hai instance cùng giá trị**, **biên số nguyên**, **nhiều trường trùng nhau**, **null** và **mutation** nếu có.
- [ ] Đã kiểm tra tác động tới ORM/proxy/record/generated code khi dùng.
- [ ] IDE và CI thực sự chạy các rule liên quan trong đúng module; suppression có lý do.
- [ ] Kết luận phân biệt **lỗi tái hiện được**, **cảnh báo tiềm năng**, **false positive có bằng chứng** và **trường hợp chưa đủ thông tin**.

## 23. Tổng kết

1. `equals` định nghĩa quan hệ bằng nhau theo hợp đồng Java; `hashCode` phải nhất quán với quan hệ đó. **Bằng nhau ⇒ cùng hash**, nhưng cùng hash không ⇒ bằng nhau.
2. `HashMap` và `HashSet` dựa trên hash/equality; dùng khóa mutable hoặc override thiếu `hashCode` có thể làm tra cứu và khử trùng lặp sai.
3. `Comparator` và `Comparable` xác định thứ tự, cần đối dấu, bắc cầu và xử lý đúng các trường hợp trả 0. **Dùng phép trừ số nguyên** để so sánh có thể tạo overflow và đảo dấu.
4. `TreeSet`/`TreeMap` xem `compare == 0` là tương đương. Một comparator hợp lệ nhưng không nhất quán với `equals` vẫn có thể trái yêu cầu nghiệp vụ; `BigDecimal` là ví dụ kinh điển.
5. `record` giúp sinh `equals`/`hashCode`, nhưng không tự làm cho các thành phần **mảng** hay object mutable trở thành giá trị bất biến có equality theo nội dung.
6. Static analyzer giỏi phát hiện **mẫu đáng ngờ**, nhưng không mặc nhiên chứng minh mọi hợp đồng cho mọi đối tượng, đường gọi, dữ liệu và runtime. Cần kết hợp mô hình miền, unit/property-based test và review.
7. Trong IDE/build/CI, hãy kiểm tra **rule nào đã chạy**, kiểu dữ liệu nào chịu ảnh hưởng, collection nào dùng quan hệ đó và kết luận có phạm vi đến đâu.

Khi gặp cảnh báo liên quan `equals`, `hashCode` hoặc comparator, đừng chỉ sửa cho mất dấu gạch đỏ. Hãy bắt đầu từ câu hỏi **“Hai giá trị nào được coi là cùng một thực thể, điều gì xác định thứ tự, và collection sẽ diễn giải hai quan hệ đó ra sao?”**. Trả lời được những câu hỏi này mới giúp sửa đúng gốc lỗi, duy trì hợp đồng Java và tránh hỏng dữ liệu một cách âm thầm.
