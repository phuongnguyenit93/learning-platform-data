# equals, hashCode và hợp đồng giá trị khi làm khóa tập hợp

Hai đối tượng Java có thể chứa **cùng dữ liệu nghiệp vụ** nhưng là **hai instance khác nhau**. Nếu ứng dụng dùng chúng làm khóa của `HashMap`, phần tử của `HashSet`, hoặc đầu vào của `Stream.distinct()`, kết quả phụ thuộc trực tiếp vào cách kiểu dữ liệu định nghĩa **bình đẳng** và **mã băm**.

Ví dụ: hai yêu cầu cùng mô tả khách hàng có mã `C-41` trong tổ chức `ACME`. Ta muốn chúng đại diện cho **cùng một khóa logic**, bất kể được giải mã từ hai JSON khác nhau và tạo thành hai object mới.

~~~java
import java.util.HashMap;
import java.util.Map;

record CustomerKey(String tenantId, String customerId) {}

CustomerKey first  = new CustomerKey("ACME", "C-41");
CustomerKey second = new CustomerKey("ACME", "C-41");

System.out.println(first == second);     // false: hai tham chiếu khác
System.out.println(first.equals(second)); // true: cùng giá trị các component

Map<CustomerKey, String> customers = new HashMap<>();
customers.put(first, "Lan");
System.out.println(customers.get(second)); // Lan
~~~

Điều kiện để `get(second)` tìm thấy dữ liệu không phải “JVM đoán hai record giống nhau”, mà là hợp đồng của `equals` và `hashCode` được `record` triển khai theo các component. Nếu tự viết một class nhưng quên hoặc viết sai hai phương thức này, ứng dụng có thể lưu **khóa trùng**, không tìm thấy dữ liệu hoặc hoạt động sai khi object thay đổi.

Bài thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Chủ đề gắn với tư duy **hàm thuần, dữ liệu bất biến, mô hình giá trị, hợp thành và xử lý tác dụng phụ**: một phép kiểm tra bằng nhau phải ổn định trên dữ liệu không đổi, và các khóa sử dụng trong tập hợp cần mang ngữ nghĩa được mô tả rõ.

Sau bài học, bạn có thể:

- Phân biệt **reference identity (`==`)**, **value equality (`equals`)** và **quan hệ thứ tự (`Comparator`)**.
- Nắm đầy đủ các luật của `equals`, `hashCode` và ý nghĩa thực tế trong `HashMap`/`HashSet`.
- Viết lớp giá trị bất biến, dùng `record` và nhận diện các trường hợp record **chưa đủ an toàn**.
- Tránh bẫy **khóa mutable**, mảng, `BigDecimal`, `Double`, kế thừa, chuẩn hóa chuỗi và khóa tổng hợp.
- Thiết kế khóa cho entity, value object, cache, grouping và xử lý dữ liệu bằng Stream.
- Kiểm thử hợp đồng bằng các ca biên và thuộc tính thay vì chỉ kiểm tra một vài ví dụ thành công.

## 1. Ba câu hỏi khác nhau: identity, equality và ordering

Đối với hai giá trị tham chiếu `a`, `b`:

| Câu hỏi | Cơ chế Java | Ý nghĩa |
| --- | --- | --- |
| **Có phải chính cùng một đối tượng?** | `a == b` | So **tham chiếu**; với primitive, `==` so giá trị primitive theo luật riêng |
| **Có bằng nhau theo hợp đồng của kiểu không?** | `a.equals(b)` | So theo logic mà class định nghĩa; có thể là bình đẳng giá trị |
| **Thứ tự của chúng ra sao?** | `comparator.compare(a,b)` | Âm/0/dương cho vị trí trước/bằng theo thứ tự/sau |

~~~java
String a = new String("java");
String b = new String("java");

System.out.println(a == b);      // false: hai instance khác
System.out.println(a.equals(b));  // true: chuỗi cùng nội dung
~~~

`==` đúng khi muốn kiểm tra **cùng reference**. Nhưng trong đa số value object, ứng dụng muốn so **nội dung có ý nghĩa**, không muốn phụ thuộc lần cấp phát.

Một điều đáng chú ý:

~~~java
record Point(int x, int y) {}

Point p1 = new Point(2, 3);
Point p2 = new Point(2, 3);

System.out.println(p1 == p2);     // false
System.out.println(p1.equals(p2)); // true
~~~

Mặc dù `p1` và `p2` là object khác nhau, `record` tự định nghĩa equality dựa trên những thành phần được khai báo. Đây là lý do Java record thường phù hợp cho **khóa dữ liệu có giá trị**.

### 1.1. Tham chiếu bằng nhau không cho biết mọi trường có bất biến

~~~java
StringBuilder builder = new StringBuilder("A");
StringBuilder alias = builder;

System.out.println(builder == alias); // true
builder.append("B");
System.out.println(alias);            // AB
~~~

Hai tên cùng trỏ một object; sửa qua một tên sẽ quan sát được qua tên kia. Điều này minh họa tại sao **value equality ổn định** thường dễ suy luận hơn **reference identity và trạng thái mutable**.

### 1.2. `equals` không đồng nghĩa “mọi thuộc tính giống nhau”

Một khóa tài khoản có thể chỉ gồm `(tenantId, accountId)`; tên hiển thị hoặc số dư **không nên** tham gia equality của khóa đó nếu nghiệp vụ định danh tài khoản bằng hai ID.

~~~text
AccountKey = (tenantId, accountId)       -- khóa logic
AccountSnapshot = (key, name, balance)   -- trạng thái có thể thay đổi
~~~

Việc chọn trường nào tham gia `equals` là **quyết định mô hình miền**, không chỉ là thao tác IDE tự sinh code.

## 2. Hợp đồng của `equals`: năm quy tắc nền tảng

Java `Object.equals` mô tả một **quan hệ tương đương** trên các tham chiếu không null. Với đối tượng `x`, `y`, `z` khác null, các luật quan trọng:

| Luật | Phát biểu | Ý nghĩa thiết kế |
| --- | --- | --- |
| **Reflexive (phản xạ)** | `x.equals(x) == true` | Một giá trị bằng chính nó |
| **Symmetric (đối xứng)** | `x.equals(y) == y.equals(x)` | Chiều so sánh không làm đổi kết quả |
| **Transitive (bắc cầu)** | Nếu `x == y` theo `equals` và `y == z`, thì `x == z` | Các nhóm giá trị bằng nhau nhất quán |
| **Consistent (nhất quán)** | So lặp lại cho cùng trạng thái liên quan cho cùng kết quả | Equality không được ngẫu nhiên/thay đổi vô cớ |
| **Non-null** | `x.equals(null) == false` | Một instance không null không bằng `null` |

Trong các công thức trên, ký hiệu `x == y` ở cột diễn giải nghĩa là **bằng nhau theo `equals`**, không phải toán tử Java `==`.

~~~java
record Key(String code) {}

Key x = new Key("K1");
Key y = new Key("K1");
Key z = new Key("K1");

System.out.println(x.equals(x));    // true
System.out.println(x.equals(y));    // true
System.out.println(y.equals(x));    // true
System.out.println(x.equals(z));    // true
System.out.println(x.equals(null)); // false
~~~

**Nhất quán không có nghĩa kết quả không bao giờ đổi khi object bị sửa.** Hợp đồng của `Object.equals` nhắc tới việc không có thông tin được dùng trong so sánh bị thay đổi. Tuy nhiên, **khóa trong hash collection cần ổn định trong thời gian lưu**; nếu có mutation trên các trường tham gia equality/hash, việc truy xuất có thể hỏng.

### 2.1. Đối xứng không phải một chi tiết tùy chọn

Nếu `a.equals(b)` là `true` nhưng `b.equals(a)` là `false`, một `HashSet` có thể đưa ra kết quả phụ thuộc thứ tự chèn hay thứ tự lời gọi, vì triển khai nội bộ có thể gọi `equals` từ một phía nhất định. Đây là dấu hiệu **kiểu dữ liệu không có quan hệ tương đương hợp lệ**.

Hãy coi các luật là **hợp đồng hành vi**, không phải những “đề xuất tối ưu hóa”.

## 3. Hợp đồng của `hashCode`: cùng giá trị phải cùng mã băm

`hashCode()` trả một số nguyên `int`. Các luật cốt lõi:

1. Trong một lần thực thi, gọi `hashCode()` nhiều lần trên cùng object phải cho cùng kết quả **nếu không có thông tin liên quan đến equality bị thay đổi**.
2. Nếu `a.equals(b)` là `true`, thì **bắt buộc** `a.hashCode() == b.hashCode()`.
3. Nếu `a.equals(b)` là `false`, **không bắt buộc** hai hash code khác nhau: **va chạm hash (hash collision)** là hợp lệ.

Biểu diễn:

\[
a \equiv b \Longrightarrow h(a)=h(b).
\]

Chiều ngược lại **không đúng**:

\[
h(a)=h(b) \;\not\Longrightarrow\; a\equiv b.
\]

Hash code không phải số định danh toàn cục và không được bảo đảm ổn định giữa các lần chạy, JVM hoặc phiên bản triển khai cho một object tùy ý. Một số lớp chuẩn như `String` có thuật toán hash được xác định, nhưng **không nên** dùng `Object.hashCode()` tùy ý làm mã nghiệp vụ bền vững hoặc một hàm băm mật mã.

### 3.1. Ví dụ hai khóa khác nhau nhưng hash giống nhau

~~~java
record BadDistributionKey(String id) {
    @Override
    public int hashCode() {
        return 1; // Hợp đồng equality/hash vẫn thỏa, nhưng phân phối tệ.
    }
}

BadDistributionKey a = new BadDistributionKey("A");
BadDistributionKey b = new BadDistributionKey("B");

System.out.println(a.equals(b)); // false
System.out.println(a.hashCode() == b.hashCode()); // true
~~~

`HashSet` vẫn **có thể giữ cả hai** vì ngoài hash nó còn phải kiểm tra equality khi xử lý phần tử trong cùng vùng tra cứu. Nhưng phân phối mã băm quá tệ có thể làm hiệu năng xấu.

**Không được** sửa hợp đồng bằng cách cho hai object khác giá trị một hash ngẫu nhiên rồi nghĩ rằng hash sẽ “chắc chắn duy nhất”. Hash code chỉ là công cụ hỗ trợ **tra cứu**, không thay thế `equals`.

## 4. HashMap và HashSet dùng cả `hashCode` lẫn `equals`

Một cách hiểu ở mức mô hình:

~~~text
put(key, value):
    1. Tính hashCode của key.
    2. Tìm vị trí/vùng lưu trữ liên quan tới hash.
    3. Dùng so sánh khóa khi cần xác định key đã tồn tại.
    4. Thêm entry mới hoặc cập nhật giá trị của key tương đương.

get(queryKey):
    1. Tính hashCode của queryKey.
    2. Tìm vùng tương ứng.
    3. Dùng equality để xác định entry phù hợp.
~~~

Đây là **mô hình khái niệm**; HashMap hiện đại có chi tiết cấu trúc bucket, resize và xử lý va chạm riêng. API không yêu cầu người dùng phụ thuộc số bucket cụ thể hoặc thứ tự duyệt.

~~~java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

record ProductKey(String sellerId, String sku) {}

ProductKey first  = new ProductKey("S1", "P100");
ProductKey second = new ProductKey("S1", "P100");

Map<ProductKey, Integer> stock = new HashMap<>();
stock.put(first, 12);

System.out.println(stock.get(second)); // 12
System.out.println(stock.containsKey(second)); // true

Set<ProductKey> keys = new HashSet<>();
System.out.println(keys.add(first));  // true
System.out.println(keys.add(second)); // false: khóa logic đã tồn tại
System.out.println(keys.size());      // 1
~~~

`HashSet` về mặt hành vi loại phần tử trùng theo `equals`/`hashCode`. `HashMap` ánh xạ **khóa logic** tới giá trị; chèn khóa tương đương có thể **thay giá trị** của entry cũ.

### 4.1. Hash trùng không có nghĩa khóa trùng

~~~java
Set<BadDistributionKey> keys = new HashSet<>();
keys.add(new BadDistributionKey("A"));
keys.add(new BadDistributionKey("B"));

System.out.println(keys.size()); // 2
~~~

Hai hash đều là 1, nhưng `equals` báo khác. Hợp đồng cho phép việc đó.

### 4.2. Bỏ qua hashCode có thể khiến equality “không có tác dụng”

Nếu một class chỉ override `equals` nhưng không override `hashCode`, nó kế thừa `Object.hashCode`. Hai instance **bằng nhau theo `equals`** có thể trả **hash khác nhau**, vi phạm hợp đồng.

Trong `HashMap`, truy vấn bằng đối tượng tương đương có thể không đến được vùng lưu entry cần tìm. Lúc đó `equals` đúng từng cặp cũng không cứu được hành vi tập hợp.

**Quy tắc thực hành:** nếu override `equals`, **phải** xây dựng `hashCode` nhất quán từ đúng những thành phần tham gia equality.

## 5. Ví dụ sai: chỉ override `equals`

~~~java
final class CustomerIdBroken {
    private final String value;

    CustomerIdBroken(String value) {
        this.value = value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof CustomerIdBroken id
            && value.equals(id.value);
    }

    // Quên override hashCode: kế thừa Object.hashCode.
}
~~~

Mã có thể làm người đọc lầm tưởng:

~~~java
CustomerIdBroken a = new CustomerIdBroken("C-41");
CustomerIdBroken b = new CustomerIdBroken("C-41");

System.out.println(a.equals(b)); // true
// Hash của a và b có thể khác: hợp đồng bị vi phạm.
~~~

**Không nên viết bài kiểm thử kỳ vọng chắc chắn hai hash sẽ khác**, vì đôi khi chúng có thể trùng tình cờ. Sai ở đây là **không có quy tắc đảm bảo bằng nhau về hash** khi `equals` báo bằng nhau.

### 5.1. Một lỗi đối xứng ngược: chỉ override `hashCode`

~~~java
final class CustomerIdAlsoBroken {
    private final String value;
    CustomerIdAlsoBroken(String value) { this.value = value; }

    @Override
    public int hashCode() { return value.hashCode(); }
    // Không override equals: Object.equals vẫn so identity.
}
~~~

Hai giá trị cùng `value` có cùng hash nhưng **vẫn khác nhau theo `equals`**. Điều này **không vi phạm hashCode contract**, vì hash collision được phép. Tuy nhiên, nó **không đạt yêu cầu nghiệp vụ** nếu mục tiêu là so khóa theo `value`.

Phân biệt rõ: “vi phạm hợp đồng Java” và “thiết kế equality không đúng mong đợi” là hai kết luận khác nhau.

## 6. Cài đặt value object bằng class bất biến

Trong Java 17, nếu cần class tự quản lý construction, có thể viết:

~~~java
import java.util.Objects;

public final class CustomerKey {
    private final String tenantId;
    private final String customerId;

    public CustomerKey(String tenantId, String customerId) {
        this.tenantId = Objects.requireNonNull(tenantId, "tenantId");
        this.customerId = Objects.requireNonNull(customerId, "customerId");
        if (tenantId.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException("Key components must be non-blank");
        }
    }

    public String tenantId() {
        return tenantId;
    }

    public String customerId() {
        return customerId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CustomerKey that)) return false;
        return tenantId.equals(that.tenantId)
            && customerId.equals(that.customerId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, customerId);
    }

    @Override
    public String toString() {
        return tenantId + "/" + customerId;
    }
}
~~~

Đây là một **class đầy đủ**, có thể đặt trong `CustomerKey.java`. Các tính chất:

- `final` không cho subclass kế thừa rồi thay đổi ngữ nghĩa equality.
- Hai field `private final` và có kiểu `String` bất biến.
- Constructor từ chối giá trị `null`/trống theo chính sách ví dụ.
- `equals` chỉ xét **tenant + customer ID**, theo mục đích định danh khóa.
- `hashCode` dùng **chính hai field ấy**, nên equal keys luôn có cùng hash.
- `toString` dùng cho trình bày/chẩn đoán; **không tự thay thế schema API hoặc phép serialize**.

Với kiểu khóa có số lượng field nhỏ, `Objects.hash(...)` dễ đọc, nhưng sử dụng varargs và có thể phát sinh chi phí cấp phát. Nếu profiling chứng minh đây là điểm nóng, có thể tự kết hợp hash hoặc dùng giải pháp phù hợp; **không cần tối ưu sớm khi chưa đo**.

### 6.1. Thứ tự các field trong hàm hash

Không có yêu cầu phải dùng duy nhất `Objects.hash`. Ví dụ một cách khác:

~~~java
@Override
public int hashCode() {
    int result = tenantId.hashCode();
    result = 31 * result + customerId.hashCode();
    return result;
}
~~~

Đoạn trên minh họa **phương thức thay thế** nếu đặt trong chính class đã định nghĩa. Miễn là hai object bằng nhau theo `equals` có cùng giá trị hai field, chúng có cùng kết quả hash. Phép toán `int` có thể tràn theo ngữ nghĩa Java, và điều đó **không tự khiến hashCode sai hợp đồng**.

Không cần cố tạo hash **duy nhất** cho mọi cặp field; miền kết quả chỉ có \(2^{32}\) giá trị nên va chạm là không tránh khỏi với miền đầu vào đủ lớn.

## 7. Record: cách viết ngắn cho mô hình giá trị

Java `record` tự sinh constructor/accessor và những thành phần quan trọng gồm `equals`, `hashCode`, `toString` dựa trên các record component.

~~~java
record CustomerKey(String tenantId, String customerId) {}
~~~

Tương đương về mục đích **value equality** với class dài hơn ở phần trước, nếu lựa chọn các component tương ứng. Có thể bổ sung constructor compact:

~~~java
import java.util.Objects;

record CustomerKey(String tenantId, String customerId) {
    CustomerKey {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(customerId, "customerId");
        if (tenantId.isBlank() || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid customer key");
        }
    }
}
~~~

Các đoạn trong hai khối là **hai cách định nghĩa lựa chọn**, không nên đặt trùng tên `CustomerKey` trong cùng package/file khi chạy nguyên trạng.

### 7.1. Tại sao record phù hợp cho HashMap key?

~~~java
import java.util.HashMap;
import java.util.Map;

record LineKey(String sku, String warehouse) {}

Map<LineKey, Integer> quantities = new HashMap<>();
quantities.put(new LineKey("P100", "HCM"), 5);
quantities.put(new LineKey("P100", "HN"), 2);

System.out.println(quantities.get(new LineKey("P100", "HCM"))); // 5
~~~

Hai component đều là chuỗi bất biến, nên equality và hash ổn định khi object không thể bị sửa bằng cách thông thường.

Nhưng kết luận **“record luôn bất biến sâu” là sai**. Record bảo vệ việc gán lại component field; một component trỏ tới mảng, list hoặc object mutable vẫn có thể bị sửa. Phần tiếp theo sẽ xem xét hậu quả.

## 8. Khóa mutable: vì sao `Map.get` có thể thất bại dù dùng chính object cũ?

Giả sử một key dùng `name` tham gia `equals` và `hashCode` nhưng trường ấy có thể đổi.

~~~java
import java.util.Objects;
import java.util.HashMap;
import java.util.Map;

final class MutableKey {
    String name;

    MutableKey(String name) { this.name = name; }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(name, that.name);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(name);
    }
}

Map<MutableKey, String> values = new HashMap<>();
MutableKey key = new MutableKey("A");

values.put(key, "stored");
System.out.println(values.get(key)); // stored

key.name = "B"; // Làm thay đổi cả equality và hash của khóa đã lưu.

System.out.println(values.get(key));
// Có thể null: entry được lưu theo hash cũ của "A".
~~~

Khi chèn, map đã tổ chức entry theo trạng thái key **tại thời điểm đó**. Sau mutation, truy vấn dùng hash mới và có thể tìm ở nơi khác. **Việc tham chiếu vẫn là cùng object không bảo đảm tìm được entry**.

Ngay cả nếu tình cờ `get(key)` còn hoạt động do hai hash trùng vùng, cấu trúc dữ liệu cũng **không có hợp đồng an toàn** khi những field tham gia equality/hash thay đổi trong lúc key đang được lưu.

### 8.1. Hậu quả trong HashSet

~~~java
import java.util.HashSet;
import java.util.Set;

Set<MutableKey> keys = new HashSet<>();
MutableKey key = new MutableKey("A");
keys.add(key);

key.name = "B";
System.out.println(keys.contains(key)); // Có thể false.
~~~

Đây không phải bug của `HashSet`; ứng dụng đã phá vỡ giả thiết ổn định của khóa.

### 8.2. Thiết kế tốt hơn

~~~java
record ImmutableKey(String name) {}

Map<ImmutableKey, String> map = new HashMap<>();
ImmutableKey oldKey = new ImmutableKey("A");
map.put(oldKey, "stored");

// Nếu ID logic đổi, tạo key mới và cập nhật cấu trúc có chủ đích.
String value = map.remove(oldKey);
map.put(new ImmutableKey("B"), value);
~~~

Trong ví dụ, khóa được thay **thông qua thao tác `remove`/`put`**, không sửa trực tiếp nội dung của đối tượng đang nằm trong map. Cần xác định nghiệp vụ có thật sự cho phép đổi định danh hay không; nhiều ID **không nên** đổi sau khi đã được cấp.

**Tính bất biến của key** là một ứng dụng thiết thực của FP: một giá trị khóa có thể được lý luận như dữ liệu không thay đổi, nhờ đó `equals`/`hashCode` không cần phụ thuộc lịch sử mutation.

## 9. Final field và record không đồng nghĩa bất biến sâu

Xét record có component là mảng:

~~~java
record Packet(byte[] bytes) {}

Packet first = new Packet(new byte[] {1, 2});
Packet second = new Packet(new byte[] {1, 2});

System.out.println(first.equals(second)); // false
~~~

**Vì sao?** Mảng Java **không override `Object.equals` theo nội dung**; hai mảng khác instance dù các phần tử giống nhau vẫn khác theo equality mặc định. Record sinh equality dựa trên component, nên ở đây nó áp dụng bình đẳng tham chiếu cho mảng.

Ngoài ra:

~~~java
byte[] original = {1, 2};
Packet packet = new Packet(original);

original[0] = 9;
System.out.println(packet.bytes()[0]); // 9
~~~

Record không tự copy mảng khi tạo và accessor cũng không tự copy khi trả về. Component field là `final`, nhưng **nội dung mảng được trỏ tới vẫn mutable**.

### 9.1. Nếu thực sự muốn equality theo nội dung mảng

Có thể viết value object và **defensive copy**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class PacketKey {
    private final byte[] bytes;

    public PacketKey(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof PacketKey that
            && Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Trong class này:

- Constructor **copy** mảng để người gọi không còn sửa được dữ liệu bên trong thông qua mảng đã truyền.
- Accessor trả **bản sao**, không lộ mảng nội bộ.
- `Arrays.equals` so nội dung từng byte.
- `Arrays.hashCode` dùng cùng nội dung cho mã băm.

Với mảng object lồng nhau, có `Arrays.deepEquals`/`Arrays.deepHashCode` cho ngữ nghĩa so sâu thích hợp; nhưng phải cân nhắc **những object bên trong** có mutable hay không, và có cần copy sâu thực sự không.

### 9.2. Collections không sửa được chưa chắc là dữ liệu bất biến sâu

~~~java
import java.util.List;

record TagKey(List<String> tags) {
    TagKey {
        tags = List.copyOf(tags);
    }
}
~~~

`List.copyOf` tạo/cho một danh sách không cho thao tác sửa phần tử ở cấp danh sách và từ chối phần tử `null`. Ở đây các phần tử là `String` bất biến, nên phù hợp cho value key nếu quy tắc **thứ tự và phần tử lặp** trong danh sách có ý nghĩa.

Nếu list chứa các object mutable, `List.copyOf` **không tự clone sâu** từng object. Thay đổi giá trị mà `equals`/`hashCode` của phần tử phụ thuộc vẫn có thể ảnh hưởng tới equality/hash của khóa chứa list.

## 10. Kế thừa: nguy cơ phá tính đối xứng của equals

Hãy thử thêm thuộc tính `color` ở subclass:

~~~java
import java.util.Objects;

class Point {
    final int x, y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof Point p
            && x == p.x && y == p.y;
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y);
    }
}

class ColorPoint extends Point {
    final String color;

    ColorPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ColorPoint p
            && super.equals(p)
            && Objects.equals(color, p.color);
    }

    @Override
    public int hashCode() {
        return Objects.hash(x, y, color);
    }
}

Point plain = new Point(1, 2);
ColorPoint red = new ColorPoint(1, 2, "red");

System.out.println(plain.equals(red)); // true
System.out.println(red.equals(plain)); // false
~~~

Đây là lỗi **đối xứng**: lớp cha xem subclass như `Point` có cùng tọa độ, còn lớp con yêu cầu đối tượng cũng là `ColorPoint` và cùng màu.

Đặc biệt, hai object có thể đã **vi phạm cả luật hash** ở chiều `plain.equals(red)` vì hash của lớp con có thêm màu.

### 10.1. Các chiến lược thiết kế

- **Ưu tiên value object `final`/`record`** nếu không cần kế thừa và equality dựa trên toàn bộ giá trị.
- Nếu yêu cầu equality chỉ trong **đúng một runtime class**, có thể dùng kiểm tra `getClass()` tương ứng và hash của class/field; đánh đổi là không thể coi subclass có cùng field là bằng nhau.
- Với hệ phân cấp thực sự cần equality xuyên subtype, phải xây một chiến lược nhất quán cho toàn bộ hierarchy, xem xét **symmetry, transitivity** và thiết kế API rõ ràng. Tránh sửa chắp vá `instanceof` ở vài lớp riêng lẻ.
- Nếu mở rộng bằng composition thay vì subclassing, nhiều mâu thuẫn equality có thể được tránh.

Mục tiêu không phải “`instanceof` luôn sai” hoặc “`getClass()` luôn đúng”. Mục tiêu là **kiểu miền có một quan hệ bằng nhau được định nghĩa nhất quán**.

## 11. BigDecimal: `equals` khác `compareTo`

`BigDecimal` là ví dụ quan trọng vì nó **giữ cả giá trị số và scale**. Hai giá trị có thể bằng nhau khi so số học nhưng **khác nhau theo `equals`**:

~~~java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.compareTo(b)); // 0
System.out.println(a.equals(b));    // false
System.out.println(a.scale());      // 1
System.out.println(b.scale());      // 2
~~~

`BigDecimal.equals` xét cả giá trị **và scale**. `compareTo` so theo thứ tự giá trị số và có thể trả 0 cho hai biểu diễn khác scale.

Điều này tác động khác nhau tới collections:

~~~java
import java.util.HashSet;
import java.util.TreeSet;
import java.util.Set;

Set<BigDecimal> hashSet = new HashSet<>();
hashSet.add(new BigDecimal("2.0"));
hashSet.add(new BigDecimal("2.00"));
System.out.println(hashSet.size()); // 2

Set<BigDecimal> treeSet = new TreeSet<>();
treeSet.add(new BigDecimal("2.0"));
treeSet.add(new BigDecimal("2.00"));
System.out.println(treeSet.size()); // 1
~~~

`HashSet` dựa vào `equals`/`hashCode`; `TreeSet` với natural ordering dựa vào `compareTo` trả 0. Hợp đồng của hai cấu trúc khác nhau nên kết quả không mâu thuẫn.

### 11.1. Chọn chính sách bằng nhau cho miền tiền tệ

Nếu nghiệp vụ coi `2.0` và `2.00` là **cùng số tiền**, cần **chuẩn hóa** hoặc mô hình hóa số tiền sao cho equality đúng nghĩa:

~~~java
import java.math.BigDecimal;

static BigDecimal normalizedNumber(BigDecimal value) {
    return value.stripTrailingZeros();
}
~~~

`stripTrailingZeros()` đưa nhiều biểu diễn cùng giá trị số về dạng chuẩn, nhưng **scale có thể âm** với số như `100`, và khi encode thành chuỗi có thể xuất hiện dạng số mũ. Nó không tự giải quyết **đơn vị tiền tệ**, quy tắc làm tròn hoặc giới hạn số chữ số.

Một thiết kế thay thế khi tiền được biểu diễn theo **đơn vị nhỏ nhất**:

~~~java
import java.math.BigInteger;
import java.util.Currency;

record MoneyKey(Currency currency, BigInteger minorUnits) {}
~~~

Kiểu này chỉ phù hợp khi ứng dụng xác định chính xác **minor unit của từng loại tiền** và cách chuyển đổi giữa số thập phân và số nguyên; không được tự lấy mọi số tiền nhân 100 cho mọi currency. Nếu ứng dụng cần nhiều thang đo hoặc quy tắc khác, nên thiết kế kiểu miền cụ thể.

## 12. Double và Float: NaN, âm không và sai số

Với `double`, **toán tử primitive `==`** không hoàn toàn giống equality của wrapper `Double`.

~~~java
System.out.println(Double.NaN == Double.NaN); // false
System.out.println(-0.0 == +0.0);             // true

System.out.println(
    Double.valueOf(Double.NaN).equals(Double.valueOf(Double.NaN))
); // true

System.out.println(
    Double.valueOf(-0.0).equals(Double.valueOf(+0.0))
); // false
~~~

`Double.equals` dựa vào biểu diễn chuẩn hóa các bit cho NaN và phân biệt dấu của zero; `Double.hashCode` nhất quán với quy tắc đó. Tương tự, `Double.compare` cung cấp thứ tự phù hợp cho sorting và phân biệt `-0.0` với `+0.0`.

### 12.1. Vì sao không dùng xấp xỉ trong equals tùy tiện?

Một ý tưởng tưởng chừng hợp lý:

~~~java
static boolean approximatelyEqual(double a, double b) {
    return Math.abs(a - b) < 0.1;
}
~~~

Nhưng:

~~~text
approximatelyEqual(0.00, 0.06) == true
approximatelyEqual(0.06, 0.12) == true
approximatelyEqual(0.00, 0.12) == false
~~~

Nó vi phạm **tính bắc cầu**. Vì vậy, **không nên thay `equals` của một giá trị dùng làm khóa tập hợp bằng so sai số epsilon đơn giản**.

Nếu miền cần phân nhóm giá trị đo có dung sai, hãy thiết kế **lượng tử hóa/bucket có quy tắc rõ**, hoặc giữ một hàm `approximatelyEqual` riêng phục vụ so sánh số học mà **không tuyên bố nó là quan hệ tương đương của key**.

Một hàm gần đúng cũng cần xử lý `NaN`, Infinity, giá trị rất lớn/nhỏ và độ chính xác tương đối/tuyệt đối theo miền bài toán. Đây là vấn đề số học khác với việc bảo đảm luật của `equals`.

## 13. Arrays, nested objects và chọn đúng độ sâu equality

Các dạng dữ liệu phức hợp đòi câu hỏi: **“Bằng nhau theo những phần nào và ở độ sâu nào?”**

| Dữ liệu | Công cụ liên quan | Cảnh báo |
| --- | --- | --- |
| Hai chuỗi `String` | `String.equals` | So nội dung mã ký tự, không tự chuẩn hóa ngôn ngữ |
| Hai list `List` | `List.equals` | Xét phần tử theo thứ tự và equality của từng phần tử |
| Hai set `Set` | `Set.equals` | Xét tập phần tử, không dựa vào thứ tự |
| Hai map `Map` | `Map.equals` | Xét ánh xạ key/value, không dựa vào thứ tự duyệt |
| Hai mảng primitive | `Arrays.equals` | So phần tử, không dùng `array.equals(...)` |
| Mảng object lồng nhau | `Arrays.deepEquals`/`deepHashCode` | Cần dữ liệu con có ngữ nghĩa equality phù hợp |
| Record có component là mảng | Generated equality theo component | Không tự so phần tử mảng |

### 13.1. List so theo thứ tự

~~~java
import java.util.List;

System.out.println(
    List.of("A", "B").equals(List.of("A", "B"))
); // true

System.out.println(
    List.of("A", "B").equals(List.of("B", "A"))
); // false
~~~

Nếu nghiệp vụ coi hai danh sách tag **không phân biệt thứ tự**, `List` không phải mô hình trực tiếp tốt nhất cho equality mong muốn. Có thể dùng một tập hợp bất biến, với chính sách rõ cho phần tử lặp và chuẩn hóa.

### 13.2. Set không xét thứ tự

~~~java
import java.util.Set;

System.out.println(
    Set.of("A", "B").equals(Set.of("B", "A"))
); // true
~~~

Nhưng **`Set.of` không biến các phần tử mutable bên trong thành immutable**. Equality của cả set vẫn phụ thuộc equality của từng phần tử.

### 13.3. Dữ liệu có chu trình tham chiếu

Với một đồ thị object có vòng tham chiếu, viết `equals` đệ quy ngây thơ có thể dẫn tới **đệ quy vô hạn**. Không phải mọi đồ thị nên được so sâu; có khi equality theo **ID node** phù hợp hơn.

Hãy xác định ranh giới value object: trường nào thuộc **giá trị**, trường nào chỉ là **tham chiếu tới entity**.

## 14. Comparator và TreeSet/TreeMap dùng quan hệ khác HashSet/HashMap

Điểm gây ngạc nhiên:

~~~java
import java.util.HashSet;
import java.util.TreeSet;
import java.util.Set;

Set<String> hashed = new HashSet<>();
hashed.add("Ab");
hashed.add("aB");
System.out.println(hashed.size()); // 2

Set<String> sorted =
    new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
sorted.add("Ab");
sorted.add("aB");
System.out.println(sorted.size()); // 1
~~~

`HashSet` dùng `String.equals`, phân biệt hoa/thường. `TreeSet` dùng **comparator được cung cấp**, trong ví dụ nó xem hai chuỗi tương đương về thứ tự khi không phân biệt hoa/thường.

Đối với sorted collections:

- `compare(a,b) == 0` xác định **cùng khóa theo thứ tự**.
- Điều đó **không nhất thiết** tương đương `a.equals(b)`.
- Nếu cần tương thích hợp đồng chung của `Set`/`Map`, comparator **nên nhất quán với `equals`** trên miền khóa.

### 14.1. Comparator tốt chưa chắc nhất quán với equals

~~~java
record Person(String id, String name) {}

java.util.Comparator<Person> byName =
    java.util.Comparator.comparing(Person::name);
~~~

Hai `Person` khác ID nhưng cùng tên **khác nhau theo `record.equals`** và **bằng nhau theo `byName.compare`**. Comparator có thể hoàn toàn hợp lệ về thứ tự, nhưng dùng nó trong `TreeSet` khiến tập hợp **không giữ được cả hai Person**.

Nếu yêu cầu lưu **mỗi ID một bản ghi** và chỉ sort theo tên để hiển thị, có thể dùng:

~~~java
java.util.Map<String, Person> byId = new java.util.HashMap<>();
java.util.List<Person> display =
    byId.values().stream()
        .sorted(byName.thenComparing(Person::id))
        .toList();
~~~

Hoặc dùng comparator trên các khóa đã thiết kế để phản ánh đúng quan hệ tương đương mong muốn.

**Không nên đồng nhất** `equals`, `Comparator.compare` và so sánh xấp xỉ số học; mỗi quan hệ có hợp đồng riêng.

## 15. Null và hợp đồng khóa trong các loại Map

`Objects.equals(a,b)` là công cụ hữu ích khi có thể gặp `null`:

~~~java
import java.util.Objects;

System.out.println(Objects.equals(null, null));  // true
System.out.println(Objects.equals("A", null));   // false
System.out.println(Objects.equals("A", "A"));    // true
~~~

Nó cũng cho phép cài `equals` an toàn với field nullable, miễn `hashCode` dùng quy tắc nhất quán, ví dụ `Objects.hashCode(field)`.

Nhưng mỗi cấu trúc collection có chính sách `null` riêng:

| Collection | Chính sách đáng chú ý |
| --- | --- |
| `HashMap` | Cho phép một key `null`, các value có thể `null` |
| `HashSet` | Cho phép một phần tử `null` |
| `ConcurrentHashMap` | Không cho key hoặc value `null` |
| `Map.of`/`Map.copyOf` | Không cho key/value `null` |
| `Set.of`/`Set.copyOf` | Không cho phần tử `null` |
| `TreeMap`/`TreeSet` | Việc chấp nhận null key/element phụ thuộc comparator và API cụ thể; natural ordering thông thường không chấp nhận `null` |

**Không nên suy ra “HashMap chấp nhận null nên mọi map đều chấp nhận”**.

### 15.1. Một key null không giống “không tìm thấy”

~~~java
import java.util.Map;
import java.util.HashMap;

Map<String, String> map = new HashMap<>();
map.put("A", null);

System.out.println(map.get("A"));       // null
System.out.println(map.get("missing")); // null
System.out.println(map.containsKey("A")); // true
~~~

Khi map cho phép `null` value, `get` trả null **không đủ** để phân biệt key không tồn tại và key có value null. Cần `containsKey` hoặc một API rõ ràng, tương tự cách phân biệt **giá trị thiếu** với **giá trị hiện diện nhưng bằng null**.

Trong kiến trúc FP, có thể đặt `Optional`/`Either`/`Result` ở biên API để diễn đạt rõ sự thiếu dữ liệu, thay vì đoán ngữ nghĩa chỉ từ `null`.

## 16. Entity equality khác value object equality

**Value object** thường được so bằng **nội dung có ý nghĩa**. Ví dụ:

~~~java
record Address(String countryCode, String postalCode, String line1) {}
record AccountKey(String tenantId, String accountId) {}
~~~

Hai `Address` giống nhau có thể được coi là cùng một địa chỉ theo mô hình ứng dụng. Hai `AccountKey` cùng hai ID có thể là cùng một định danh logic.

**Entity** lại có **danh tính theo thời gian**: số dư, tên hiển thị, trạng thái có thể thay đổi mà entity vẫn là cùng đối tượng nghiệp vụ.

~~~java
record AccountSnapshot(
    AccountKey key,
    String displayName,
    long balanceCents
) {}
~~~

Hai snapshot của cùng tài khoản ở hai thời điểm có thể **khác `equals`** nếu record so tất cả component, dù chúng cùng `AccountKey`. Điều đó **không sai**: snapshot và identity là hai khái niệm khác nhau.

### 16.1. Không tự động đưa mọi field mutable vào equals của entity

Nếu một entity đang nằm trong `HashSet` và `hashCode` phụ thuộc số dư, việc cập nhật số dư có thể phá tra cứu. Một cách thiết kế là **đưa khóa định danh ổn định ra kiểu riêng**:

~~~java
record AccountId(String tenant, String number) {}

record AccountState(
    AccountId id,
    long balanceCents,
    int version
) {}
~~~

`Map<AccountId, AccountState>` có khóa bất biến và giá trị trạng thái có thể được thay bằng snapshot mới.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<AccountId, AccountState> states = new HashMap<>();
AccountId key = new AccountId("ACME", "A100");
states.put(key, new AccountState(key, 10_000, 1));

states.put(key, new AccountState(key, 12_000, 2));
~~~

Ở đây **identity** là `AccountId`, còn **state** là `AccountState`. Việc thay snapshot không làm hash của khóa thay đổi.

### 16.2. ID được tạo sau khi lưu gây bài toán vòng đời

Trong ORM hoặc persistence framework, entity có thể **chưa có database ID trước lần lưu đầu tiên**. Nếu viết `equals/hashCode` dựa vào ID có thể chuyển từ `null` sang giá trị thật, object làm khóa hash collection có thể thay hash ngay sau khi persist.

Các chiến lược khả dĩ:

- Cấp **ID ổn định từ lúc khởi tạo** nếu nghiệp vụ cho phép.
- Chỉ dùng một **immutable key/DTO** đã có định danh ổn định trong map/set.
- Áp dụng chiến lược equality do framework khuyến cáo khi cần entity proxy và vòng đời persistence đặc biệt.
- Tránh dùng entity mutable hoặc chưa có ID như hash key khi chưa hiểu chính xác hợp đồng.

**Không có một công thức `equals` chung an toàn cho mọi entity ORM.** Chiến lược phụ thuộc vào thời điểm cấp ID, proxy, kế thừa, phiên giao dịch và khái niệm identity của miền.

## 17. Chuẩn hóa khóa: cùng văn bản nhìn giống nhau chưa chắc bằng nhau

Java `String.equals` so nội dung chuỗi theo đơn vị mã ký tự, không tự **chuẩn hóa Unicode**, chuyển hoa/thường hay bỏ khoảng trắng.

Hai cách biểu diễn Unicode có thể nhìn tương tự nhưng có code point khác nhau, nên không được khẳng định chúng `equals` nếu chưa chuẩn hóa.

~~~java
import java.text.Normalizer;

String composed = "\u00E9";   // "é" dạng một code point
String decomposed = "e\u0301"; // "e" + dấu kết hợp

System.out.println(composed.equals(decomposed)); // false

String a = Normalizer.normalize(composed, Normalizer.Form.NFC);
String b = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
System.out.println(a.equals(b)); // true
~~~

Nếu miền quyết định hai biểu diễn phải là **cùng khóa**, normalize trước khi tạo value object:

~~~java
import java.text.Normalizer;
import java.util.Objects;

record NormalizedLabel(String value) {
    NormalizedLabel {
        Objects.requireNonNull(value, "value");
        value = Normalizer.normalize(value, Normalizer.Form.NFC);
    }
}
~~~

### 17.1. Quy tắc so không phân biệt hoa/thường phải thuộc hợp đồng miền

~~~java
import java.util.Locale;

String canonical = rawInput.toLowerCase(Locale.ROOT);
~~~

`Locale.ROOT` hữu ích cho một số khóa kỹ thuật không phụ thuộc locale, nhưng **không tự bảo đảm cách so sánh danh tính phù hợp mọi ngôn ngữ và mọi miền**. Với mã đăng nhập, tên người, slug, ID sản phẩm hoặc email, chính sách canonicalization có thể khác nhau.

Nếu khóa mang ý nghĩa bảo mật, phải xác định rõ quy tắc được cho phép và tránh chuẩn hóa làm hai tài khoản/định danh khác nhau bị gộp ngoài ý muốn.

### 17.2. Khóa giá trị nên được tạo qua constructor/factory có kiểm tra

~~~java
record TenantKey(String value) {
    TenantKey {
        if (value == null || !value.matches("[A-Z0-9]{2,12}")) {
            throw new IllegalArgumentException("Invalid tenant key");
        }
    }
}
~~~

Khi chỉ cho phép một dạng chính tắc, hai object của cùng ID có equality/hash ổn định. Đây là cách biến một điều kiện nghiệp vụ thành **bất biến của kiểu dữ liệu**, thay vì mỗi lần lookup lại tự xử lý khoảng trắng/hoa thường.

## 18. Khóa tổng hợp: ưu tiên record thay chuỗi ghép tùy tiện

Ví dụ kho dữ liệu cần khóa `(country, orderNumber)`. Cách dễ sai là nối chuỗi:

~~~java
String badKey = country + ":" + orderNumber;
~~~

Nếu các thành phần có thể chứa dấu phân cách, hai cặp khác nhau **có thể tạo cùng chuỗi**. Ví dụ:

~~~text
("A:B", "C") -> "A:B:C"
("A", "B:C") -> "A:B:C"
~~~

Giải pháp:

~~~java
record OrderKey(String country, String orderNumber) {}

OrderKey first  = new OrderKey("A:B", "C");
OrderKey second = new OrderKey("A", "B:C");

System.out.println(first.equals(second)); // false
~~~

Record so từng component và sinh hash tương ứng, không phụ thuộc cách ghép chuỗi hay ký tự phân cách.

### 18.1. Nếu cần serialize key thành văn bản

Có thể thiết kế schema có escape/length-prefix rõ hoặc dùng JSON/Protocol Buffers với các trường riêng. Không nên coi `record.toString()` là định dạng lưu trữ bền vững, vì đó là biểu diễn phục vụ quan sát, không thay thế hợp đồng serialization/version.

### 18.2. Dùng khóa tổng hợp trong Map

~~~java
import java.util.Map;
import java.util.HashMap;

record OrderLineKey(String orderId, String productSku) {}

Map<OrderLineKey, Long> quantities = new HashMap<>();
quantities.put(new OrderLineKey("O1", "P1"), 3L);
quantities.put(new OrderLineKey("O1", "P2"), 5L);

System.out.println(
    quantities.get(new OrderLineKey("O1", "P1"))
); // 3
~~~

Không cần duy trì **một chuỗi đặc biệt** cho tên khóa; các thành phần của miền được trình bày tường minh.

## 19. Stream `distinct`, `groupingBy` và `toMap` đều dựa vào equality của khóa

Hợp đồng equality không chỉ quan trọng trong HashMap được tạo trực tiếp. Nhiều pipeline Functional Programming của Java dùng nó **gián tiếp**.

### 19.1. `distinct`: loại giá trị trùng theo equals

~~~java
import java.util.List;

record Item(String sku, String warehouse) {}

List<Item> items = List.of(
    new Item("P1", "HCM"),
    new Item("P1", "HCM"),
    new Item("P1", "HN")
);

List<Item> unique = items.stream().distinct().toList();
System.out.println(unique.size()); // 2
~~~

`Stream.distinct` sử dụng **equality của phần tử**, không đoán rằng hai object có cùng bộ nhớ hoặc cùng tên hiển thị. Với ordered streams, nó giữ phần tử xuất hiện đầu tiên trong mỗi nhóm tương đương; với unordered streams, yêu cầu giữ phần tử đầu tiên không áp dụng như vậy.

### 19.2. `groupingBy`: khóa nhóm phải có ngữ nghĩa đúng

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Purchase(String tenant, String sku, long cents) {}
record GroupKey(String tenant, String sku) {}

List<Purchase> purchases = List.of(
    new Purchase("ACME", "P1", 100),
    new Purchase("ACME", "P1", 200),
    new Purchase("BETA", "P1", 300)
);

Map<GroupKey, Long> revenue = purchases.stream()
    .collect(Collectors.groupingBy(
        p -> new GroupKey(p.tenant(), p.sku()),
        Collectors.summingLong(Purchase::cents)
    ));

System.out.println(revenue.get(new GroupKey("ACME", "P1")));
// 300
~~~

`GroupKey` là record bất biến. Nếu nó bị thay bằng một class chỉ override `equals` mà quên `hashCode`, kết quả grouping có thể không gom đúng các phần tử tương đương.

**Chú ý:** `Collectors.summingLong` và phép cộng `long` theo Java có thể tràn khi tổng vượt phạm vi. Đối với tiền thực, cần giới hạn dữ liệu hoặc dùng kiểu/cách tổng hợp có xử lý overflow và đơn vị tiền tệ thích hợp. Đúng `equals/hashCode` **không tự chứng minh phép cộng là an toàn**.

### 19.3. `toMap` xử lý khóa trùng ra sao?

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String sku, String name) {}

List<Product> products = List.of(
    new Product("P1", "Bút A"),
    new Product("P1", "Bút B")
);

// Sẽ ném IllegalStateException vì khóa "P1" bị trùng:
// Map<String, String> names = products.stream()
//     .collect(Collectors.toMap(Product::sku, Product::name));
~~~

Nếu nghiệp vụ cho phép trùng, phải có **chính sách gộp**:

~~~java
Map<String, String> names = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Product::name,
        (first, second) -> first
    ));
~~~

Ở đây giữ tên của phần tử được encounter trước theo tuần tự đã chọn; không nên áp dụng quy tắc này máy móc trong pipeline song song hoặc khi nguồn dữ liệu không có thứ tự ổn định mà nghiệp vụ lại yêu cầu một kết quả cố định.

**Quan trọng:** việc `toMap` nhận định hai khóa trùng phụ thuộc vào **equality/hash** của kiểu khóa; không chỉ phụ thuộc chuỗi hiển thị.

## 20. HashMap, LinkedHashMap, ConcurrentHashMap và IdentityHashMap

Các collection có tên tương tự có thể khác ở **thứ tự duyệt, đồng thời hoặc quan hệ so khóa**.

| Kiểu | Khóa được so bằng | Đặc điểm sử dụng |
| --- | --- | --- |
| `HashMap<K,V>` | `equals`/`hashCode` | Tra cứu hash, **không hứa hẹn thứ tự duyệt** |
| `LinkedHashMap<K,V>` | `equals`/`hashCode` | Có chính sách thứ tự duyệt dựa trên linked entries, mặc định theo insertion order |
| `ConcurrentHashMap<K,V>` | `equals`/`hashCode` | Hỗ trợ thao tác đồng thời; **không cho null key/value** |
| `IdentityHashMap<K,V>` | **Reference identity (`==`)** | Trường hợp đặc biệt cần phân biệt instance vật lý, không phải value equality |
| `TreeMap<K,V>` | `Comparator` hoặc natural ordering | Thứ tự theo so sánh, key tương đương nếu `compare == 0` |

Ví dụ `IdentityHashMap`:

~~~java
import java.util.IdentityHashMap;
import java.util.Map;

record Key(String value) {}

Map<Key, Integer> identityMap = new IdentityHashMap<>();
identityMap.put(new Key("A"), 1);
identityMap.put(new Key("A"), 2);

System.out.println(identityMap.size()); // 2
~~~

Hai record **bằng nhau theo `equals`** nhưng được tạo thành **hai instance**, nên `IdentityHashMap` coi là hai key khác. Đây là cấu trúc chuyên biệt cho những tình huống như theo dõi đồ thị object bằng identity; **không nên** dùng nó để thay thế `HashMap` cho khóa nghiệp vụ.

### 20.1. Khóa đúng vẫn chưa bảo đảm thread safety

`HashMap` thông thường **không phải cấu trúc để nhiều luồng ghi đồng thời mà không có đồng bộ phù hợp**. Một khóa record bất biến giúp equality ổn định, nhưng không biến map thành concurrent collection.

Nếu dùng `ConcurrentHashMap`, cần hiểu ngữ nghĩa của `compute`, `merge`, atomicity ở mức thao tác và rủi ro callback có side effect. Đừng cho rằng “hàm callback” luôn thuần hoặc được gọi đúng một lần bất kể tranh chấp.

### 20.2. Hash code không phải cơ chế bảo mật

Hash của `Object.hashCode`/`String.hashCode` **không phải hash mật mã** và không phù hợp làm chữ ký, mã xác thực, token bí mật hoặc fingerprint chống giả mạo.

Các trường hợp khóa do người dùng bên ngoài kiểm soát với số lượng lớn có thể cần giới hạn tài nguyên và chống tấn công ép nhiều khóa va chạm; chọn một value object có hash hợp lệ **không tự giải quyết mọi vấn đề bảo mật/hiệu năng**.

## 21. Case study: gộp dòng đơn hàng theo khóa giá trị

Giả sử một hệ thống kho nhận nhiều dòng `(sku, warehouse, quantity)`. Nghiệp vụ muốn gộp các dòng có **cùng SKU và kho**, rồi trả một danh sách kết quả, nhưng **không sửa input**.

Ví dụ Java 17 tự chứa:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class AggregateOrderLines {

    record Line(String sku, String warehouse, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(warehouse, "warehouse");
            if (sku.isBlank() || warehouse.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
    }

    record LineKey(String sku, String warehouse) {}

    static List<Line> aggregate(List<Line> input) {
        Objects.requireNonNull(input, "input");
        Map<LineKey, Integer> totals = new LinkedHashMap<>();

        for (Line line : input) {
            LineKey key = new LineKey(line.sku(), line.warehouse());
            totals.merge(
                key,
                line.quantity(),
                (oldValue, newValue) -> Math.addExact(oldValue, newValue)
            );
        }

        return totals.entrySet().stream()
            .map(entry -> new Line(
                entry.getKey().sku(),
                entry.getKey().warehouse(),
                entry.getValue()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Line> before = List.of(
            new Line("P1", "HCM", 2),
            new Line("P2", "HN", 5),
            new Line("P1", "HCM", 3),
            new Line("P1", "HN", 4)
        );

        List<Line> after = aggregate(before);
        after.forEach(System.out::println);

        System.out.println("Input size: " + before.size()); // 4
        System.out.println("Output size: " + after.size()); // 3
    }
}
~~~

Kết quả theo thứ tự xuất hiện đầu tiên của mỗi khóa:

~~~text
Line[sku=P1, warehouse=HCM, quantity=5]
Line[sku=P2, warehouse=HN, quantity=5]
Line[sku=P1, warehouse=HN, quantity=4]
Input size: 4
Output size: 3
~~~

Các điểm đáng chú ý:

1. **`LineKey` chỉ chứa những field định danh nhóm**, không chứa `quantity`; nếu quantity tham gia key, hai dòng có cùng SKU/kho nhưng khác số lượng sẽ không được gộp.
2. `record` tự cung cấp equality/hash theo `sku` và `warehouse`, đều là `String` bất biến.
3. `LinkedHashMap` giữ **thứ tự chèn khóa đầu tiên**, giúp đầu ra ví dụ ổn định theo encounter order của input.
4. `Math.addExact` phát hiện tràn `int` bằng exception, thay vì âm thầm tạo tổng sai; một API thực tế có thể chuyển lỗi đó thành `Result` có kiểu.
5. Hàm `aggregate` dùng **map mutable cục bộ**, nhưng không sửa input, không chia sẻ map ra ngoài và không gây I/O. Đây có thể được coi là **phép tính thuần theo hành vi quan sát** với những đầu vào value bất biến đã định nghĩa.
6. Kết quả `.toList()` là danh sách không cho phép sửa cấu trúc; mỗi phần tử là record chứa string và primitive nên có ngữ nghĩa giá trị ổn định.

### 21.1. Có phải Functional Programming cấm mọi biến mutable cục bộ?

Không. **Referential transparency** nói về hành vi quan sát được của hàm: cùng đầu vào cho cùng kết quả, không có thay đổi ngoại lai. Sử dụng một builder cục bộ không thoát ra ngoài có thể là chi tiết triển khai thuần theo quan sát và tiết kiệm bộ nhớ.

Ngược lại, nếu `aggregate` sửa một `Map` toàn cục hoặc object được người gọi truyền vào, kết quả có thể phụ thuộc lịch sử lời gọi và khó kiểm thử hơn.

**Thiết kế FP không phải mục tiêu “không có dấu `=` hoặc không dùng vòng `for`”; nó hướng tới mô hình dữ liệu, luật hợp thành và kiểm soát hiệu ứng rõ ràng.**

## 22. Kiểm thử equals và hashCode theo luật

Kiểm thử một value object cần nhiều hơn `assertEquals(new Key("A"), new Key("A"))`. Hãy kiểm tra **hợp đồng**.

### 22.1. Ví dụ JUnit Jupiter

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.HashMap;
import java.util.Map;

class CustomerKeyTest {
    record Key(String tenant, String customer) {}

    @Test
    void satisfiesEqualityAndHashContract() {
        Key a = new Key("ACME", "C-41");
        Key b = new Key("ACME", "C-41");
        Key c = new Key("ACME", "C-41");
        Key other = new Key("ACME", "C-42");

        // Reflexive / non-null
        assertEquals(a, a);
        assertNotEquals(a, null);

        // Symmetric
        assertEquals(a, b);
        assertEquals(b, a);

        // Transitive
        assertEquals(b, c);
        assertEquals(a, c);

        // Equal values must have equal hash codes
        assertEquals(a.hashCode(), b.hashCode());

        // Not every key is equal
        assertNotEquals(a, other);

        Map<Key, String> map = new HashMap<>();
        map.put(a, "Lan");
        assertEquals("Lan", map.get(b));
    }
}
~~~

Đoạn kiểm thử cần dependency JUnit Jupiter trong dự án. Tất cả các assertion ở trên xác nhận **một số mẫu dữ liệu**, chưa phải chứng minh tổng quát.

### 22.2. Property-based testing

Với các đầu vào `x`, `y`, `z` được tạo từ **miền hợp lệ**:

~~~text
reflexive:
  x.equals(x) == true

symmetric:
  x.equals(y) == y.equals(x)

transitive:
  nếu x.equals(y) và y.equals(z) thì x.equals(z)

hash consistency:
  nếu x.equals(y) thì x.hashCode() == y.hashCode()

null:
  x.equals(null) == false

stability:
  lặp phép so khi dữ liệu không đổi cho cùng kết quả
~~~

Trong một bài property-based test, nên đặc biệt tạo **các object khác reference nhưng cùng thành phần giá trị**, các đối tượng gần giống nhau (khác đúng một field), trường hợp biên và dữ liệu không hợp lệ nếu constructor có validation.

### 22.3. Kiểm thử collection thực tế

Ngoài kiểm tra phương thức:

- `HashSet.add` hai khóa tương đương chỉ tăng size một lần.
- `HashMap.put`/`get` bằng **instance khác nhưng cùng giá trị** vẫn tra cứu được.
- Không làm mutable key đổi hash trong lúc đang lưu.
- `TreeSet`/`TreeMap` được kiểm thử **riêng** theo comparator nếu sử dụng.
- Khi schema khóa được normalize, cả hai dạng đầu vào tương đương đi tới cùng **canonical key**.

Đừng viết test yêu cầu **hai object khác nhau phải có hash khác nhau**; Java không hứa điều đó.

## 23. Những ngộ nhận và dấu hiệu lỗi thường gặp

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “Hai object khác reference thì không thể bằng nhau.” | `equals` có thể diễn đạt **value equality** độc lập với `==`. |
| “Override `equals` là đủ cho HashMap.” | Phải có `hashCode` nhất quán. |
| “Hai object khác nhau phải có hash khác nhau.” | **Collision là hợp lệ**; chỉ equal objects bắt buộc hash bằng nhau. |
| “HashCode là ID của dữ liệu.” | Chỉ là giá trị băm `int` dùng tra cứu; không bảo đảm duy nhất/bền vững. |
| “Cùng hash thì chắc chắn cùng khóa.” | Vẫn cần `equals` để phân biệt collision. |
| “Đổi field của key sau khi put không sao.” | Có thể làm `get`, `contains`, `remove` thất bại hoặc hành vi không nhất quán. |
| “`final` field nghĩa là object lồng nhau không thay đổi.” | `final` cấm gán lại tham chiếu field, không tự deep freeze. |
| “Record so mảng theo nội dung.” | Generated record equality dùng equality của array component, vốn thường là reference identity. |
| “`Objects.hash` giúp sửa mọi lỗi equality.” | Cần **cùng bộ field** và **luật equality đúng**; hash không thay thế logic nghiệp vụ. |
| “Dùng epsilon trong `equals` cho Double là an toàn.” | Phép so gần đúng thường **không bắc cầu**, không phù hợp làm quan hệ tương đương. |
| “`BigDecimal.compareTo == 0` thì `BigDecimal.equals == true`.” | Scale khác có thể khiến `equals` false. |
| “TreeSet dùng `equals` giống HashSet.” | TreeSet dựa trên `Comparator`/`Comparable` trả 0. |
| “`String.equals` tự nhận biết Unicode tương đương.” | Phải có chính sách normalization/canonicalization nếu miền yêu cầu. |
| “Bình đẳng entity phải xét mọi trạng thái mutable.” | Entity identity có thể tách khỏi state; key ổn định thường hợp lý hơn. |
| “List.copyOf biến toàn bộ object con thành bất biến.” | Nó không thực hiện deep copy trên object con. |
| “Dùng ConcurrentHashMap sẽ tự sửa khóa có hash thay đổi.” | Map concurrent vẫn cần key có equality/hash ổn định. |
| “Lập trình hàm cấm hoàn toàn local mutable map.” | Điều cần kiểm soát là **hiệu ứng quan sát được và dữ liệu chia sẻ**. |

## 24. Bài tập thực hành có lời giải

### Bài 1 — Identity và value

~~~java
record Key(String value) {}

Key a = new Key("K1");
Key b = new Key("K1");
~~~

**Câu hỏi:** `a == b`, `a.equals(b)`, `a.hashCode() == b.hashCode()` là gì?

**Lời giải:** `false`, `true`, `true`. Hai record là hai instance, nhưng cùng component. Equal objects bắt buộc có hash bằng nhau.

### Bài 2 — Chỉ override equals

Một class override `equals` để so `code`, không override `hashCode`. Vì sao `HashMap.get(new Key("A"))` có thể không thấy entry đã put bằng một `Key("A")` khác?

**Lời giải:** Hai object được định nghĩa bằng nhau nhưng có thể có hash code khác vì kế thừa `Object.hashCode`. Map dùng hash để định vị vùng tra cứu, nên vi phạm hợp đồng có thể khiến lookup thất bại. Cần override `hashCode` theo cùng `code`.

### Bài 3 — Hash collision

Hai object `a`, `b` có `hashCode() == 1` nhưng `a.equals(b) == false`. Có được phép cùng nằm trong `HashSet` không?

**Lời giải:** Có. Hash collision hợp lệ; set phải phân biệt chúng bằng equality. Tuy nhiên, nhiều collision có thể làm hiệu năng tệ.

### Bài 4 — Mutable key

Một key có `name = "A"` được put vào `HashMap`, sau đó sửa thành `"B"`. Vì sao gọi `get` bằng chính reference đó vẫn có thể thất bại?

**Lời giải:** Entry được tổ chức dựa trên hash cũ, còn query tính hash theo trạng thái mới. Map không tự di chuyển entry khi field của key bị sửa. Cần khóa bất biến hoặc remove/reinsert theo quy tắc có kiểm soát.

### Bài 5 — Record với mảng

~~~java
record Bytes(byte[] data) {}

Bytes x = new Bytes(new byte[] {1, 2});
Bytes y = new Bytes(new byte[] {1, 2});
~~~

**Câu hỏi:** `x.equals(y)` là `true` không?

**Lời giải:** Không. Hai component là hai mảng khác reference; Java array không cung cấp equality theo nội dung. Nếu cần byte sequence equality, viết class dùng `Arrays.equals`/`Arrays.hashCode` và defensive copy, hoặc mô hình bất biến phù hợp.

### Bài 6 — BigDecimal

So `new BigDecimal("4.0")` và `new BigDecimal("4.00")` bằng `equals`, `compareTo`, `HashSet` và `TreeSet`.

**Lời giải:** `equals` là `false`; `compareTo` trả 0. `HashSet` có thể giữ cả hai, còn `TreeSet` theo natural ordering xem là một khóa thứ tự. Nếu nghiệp vụ coi chúng là cùng số tiền, hãy thiết kế canonical form hoặc Money value object với scale/đơn vị rõ ràng.

### Bài 7 — Chọn identity cho entity

Hệ thống lưu tài khoản có `id`, `displayName`, `balance`. Phải làm khóa map theo cả ba field không?

**Gợi ý:** Không nên mặc định. `displayName` và `balance` có thể thay đổi, làm khóa mất ổn định. `AccountId` bất biến làm key, còn `AccountState` làm value có thể thay theo thời gian là một thiết kế rõ ràng hơn.

### Bài 8 — Phân biệt TreeSet và HashSet

~~~java
Set<String> a = new HashSet<>();
Set<String> b = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

a.add("Ab"); a.add("aB");
b.add("Ab"); b.add("aB");
~~~

**Đáp án:** `a.size() == 2`, `b.size() == 1`. `String.equals` phân biệt hoa/thường; comparator của TreeSet không phân biệt hoa/thường.

### Bài 9 — Epsilon có hợp lệ cho equals?

Một class định nghĩa hai số bằng nhau nếu độ chênh nhỏ hơn `0.1`. Chứng minh nó có thể vi phạm một luật.

**Lời giải:** `0.00` gần `0.06`; `0.06` gần `0.12`; nhưng `0.00` không gần `0.12` theo ngưỡng `< 0.1`. Vi phạm **bắc cầu**, do đó không phù hợp cho `equals` của hash key.

### Bài 10 — Thiết kế composite key

Hai field `country` và `code` có thể chứa ký tự `:`. Có nên làm key bằng `country + ":" + code` không?

**Lời giải:** Dễ va chạm giữa các cặp thành phần khác nhau. Dùng `record Key(String country, String code) {}` hoặc một encoding có escape/schema rõ.

### Bài 11 — Pipeline groupingBy

Mỗi dòng bán hàng có `tenant`, `sku`, `amount`. Hãy đề xuất khóa để tính tổng theo **tenant + sku**; không được gộp hai tenant khác nhau có cùng SKU.

**Lời giải:**

~~~java
record GroupKey(String tenant, String sku) {}

Map<GroupKey, Long> totals = sales.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        s -> new GroupKey(s.tenant(), s.sku()),
        java.util.stream.Collectors.summingLong(Sale::amount)
    ));
~~~

Đây là mã minh họa với kiểu `Sale` và biến `sales` được định nghĩa trong ứng dụng. Cần xét giới hạn cộng `long` và chính sách nhóm theo dữ liệu thực tế.

### Bài 12 — Chọn bộ kiểm thử

Để kiểm tra `equals/hashCode` của `CustomerKey`, những case nào quan trọng?

**Gợi ý:** reflexive, symmetric, transitive, non-null, hai instance cùng field có hash bằng nhau, hai key khác một field không equal, lookup trong HashMap bằng instance khác vẫn hoạt động, dữ liệu không bị mutate khi đang là key, và chuẩn hóa đầu vào nếu hợp đồng yêu cầu.

## 25. Checklist trước khi dùng một đối tượng làm khóa

1. **Khóa biểu diễn điều gì?** Identity của entity, nội dung value object, hay quy tắc gom nhóm?
2. **Những field nào xác định equality?** Có đưa nhầm trạng thái mutable, mô tả hiển thị hoặc dữ liệu phụ vào khóa không?
3. **`equals` có thỏa năm luật không?** Đặc biệt đối xứng/bắc cầu nếu class có kế thừa.
4. **`hashCode` có dùng cùng thông tin với `equals` không?** Equal keys bắt buộc hash bằng nhau.
5. **Đã hiểu collision chưa?** Không yêu cầu hash duy nhất và không dùng hash làm ID.
6. **Khóa có bất biến suốt thời gian nằm trong map/set không?** Kể cả object lồng nhau, mảng, list hoặc field từ ORM?
7. **Record có component mutable không?** Cần defensive copy và equality sâu khác mặc định không?
8. **Số học có đặc điểm equality riêng không?** `BigDecimal` scale; `Double` NaN/zero; so xấp xỉ?
9. **Chuỗi đã có chính sách canonicalization chưa?** Unicode, hoa/thường, khoảng trắng, định danh kỹ thuật?
10. **Hash collection hay sorted collection?** `HashMap`/`HashSet` dùng equals/hash; `TreeMap`/`TreeSet` dùng comparator trả 0.
11. **Collection có chính sách null hoặc đồng thời riêng không?** Có đang dùng `ConcurrentHashMap`, `Map.of`, `IdentityHashMap` không?
12. **Các bước `distinct`, `groupingBy`, `toMap` dùng key nào?** Có chính sách trùng và overflow rõ không?
13. **Đã kiểm thử các luật và case biên chưa?** Bao gồm instance khác nhưng cùng giá trị, mutation, mảng và BigDecimal.
14. **Có đang đòi Java hashCode làm việc nó không hứa?** Không dùng như khóa bền vững, hash mật mã hoặc ID toàn cục.

**`equals` xác định khi nào hai giá trị được coi là cùng một giá trị logic; `hashCode` giúp các cấu trúc hash tra cứu giá trị đó một cách hiệu quả.** Hai cơ chế chỉ hoạt động đáng tin cậy khi chúng tuân theo luật chung và những thông tin tham gia equality/hash **ổn định trong thời gian đối tượng làm khóa**. Với Java hiện đại, `record`, class bất biến, khóa tổng hợp có kiểu và việc tách **entity identity** khỏi **mutable state** giúp thiết kế đơn giản hơn. Nhìn từ Functional Programming, đây là một ứng dụng trực tiếp của tư duy dữ liệu giá trị: **cùng dữ liệu, cùng ý nghĩa**, không dựa vào lịch sử cấp phát hay mutation ẩn, đồng thời giữ rõ ranh giới giữa cấu trúc dữ liệu, các phép biến đổi thuần và tác dụng phụ của ứng dụng.
