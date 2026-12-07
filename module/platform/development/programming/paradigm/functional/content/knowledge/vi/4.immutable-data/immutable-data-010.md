# Cập nhật dữ liệu lồng nhau và giới hạn của sao chép thủ công

Một object bất biến đơn giản thường dễ cập nhật: thay vì sửa `point.x`, tạo `new Point(newX, point.y())`. Nhưng dữ liệu ứng dụng hiếm khi chỉ có hai trường. Một đơn hàng có khách hàng, địa chỉ, danh sách dòng hàng, thuộc tính giao hàng, phiếu giảm giá và nhiều cấp object khác. Khi muốn đổi **thành phố trong địa chỉ giao hàng** mà không sửa dữ liệu cũ, ta cần trả về một **cây giá trị mới**, giữ nguyên những nhánh không liên quan và bảo vệ các bất biến của toàn bộ mô hình.

Thách thức ở đây không phải cú pháp `new`, mà là **quyền sở hữu, sao chép đúng đường đi, không bỏ sót field, không làm rò object mutable và không làm mất cập nhật của người khác**. Việc viết thủ công `new Order(new Customer(new Address(...)), ...)` có thể phù hợp với mô hình nhỏ; khi cây dữ liệu lớn hoặc schema thay đổi, cách này nhanh chóng trở nên khó đọc và dễ sai.

Bài học thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Nó nối liền tính thuần của hàm, immutable values, hợp thành hàm, cấu trúc dữ liệu persistent và đánh đổi thực tế khi áp dụng lập trình hàm trong Java. Ví dụ chính sử dụng Java 17+ với `record`, `List`, `Map` và các lớp immutable thông thường; các ý tưởng áp dụng tương tự ở các ngôn ngữ khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa cập nhật lồng nhau như phép biến đổi **old value → new value**, không phải sửa tại chỗ.
2. Phân biệt **sao chép nông**, **sao chép sâu**, **path copying** và **structural sharing**.
3. Xác định những nút tổ tiên cần tạo lại khi một trường nằm sâu trong cây thay đổi.
4. Biết vì sao `final`, record, `List.copyOf` hoặc `Map.copyOf` không tự đóng băng mọi object con.
5. Xây các phương thức `withX` và thao tác theo nghiệp vụ để tránh chuỗi constructor thủ công trải khắp code.
6. Cập nhật một phần tử trong `List` hoặc một value trong `Map` mà không làm thay đổi phiên bản cũ.
7. Quy định rõ hành vi khi ID/key không tồn tại, trùng lặp, null và vi phạm bất biến miền.
8. Nhận diện lỗi **bỏ sót field**, dùng nhầm snapshot, cập nhật một nhánh nhưng quên nhánh khác, và chia sẻ mutable reference.
9. Phân biệt cập nhật trên **một snapshot bất biến** với **ghi dữ liệu đồng thời** vào DB hoặc state holder.
10. Hiểu vì sao sao chép toàn bộ cây có thể tốn \(O(n)\) và khi nào persistent collection với structural sharing phù hợp.
11. Giải thích khái niệm **lens/optic** ở mức mô hình mà không bắt buộc phụ thuộc một thư viện.
12. Thực hành chương trình Java 17 tự chứa, kiểm thử JUnit 5 và các thuộc tính bảo toàn dữ liệu.

## 2. Sơ đồ dữ liệu lồng nhau: cập nhật lá không chỉ là sửa một dòng

Giả sử `Order` chứa:

```text
Order
├── id
├── version
├── customer
│   ├── id
│   └── address
│       ├── street
│       ├── city
│       └── postalCode
├── lines: List<OrderLine>
│   ├── line-1 (sku, quantity, unitPriceCents)
│   └── line-2 (sku, quantity, unitPriceCents)
└── notes: Map<String, String>
```

Muốn thay `city` từ “Hà Nội” thành “Đà Nẵng”, ta không thể gọi `order.customer().address().setCity(...)` nếu tất cả kiểu là immutable. Thay vào đó phải xây một kết quả có **đường đi mới tới lá**:

```mermaid
flowchart TB
  O1["Order cũ"] --> C1["Customer cũ"]
  C1 --> A1["Address cũ: Hà Nội"]
  O1 --> L["List<OrderLine> không đổi"]
  O1 --> N["Map notes không đổi"]
  O2["Order mới"] --> C2["Customer mới"]
  C2 --> A2["Address mới: Đà Nẵng"]
  O2 --> L
  O2 --> N
```

Hai phiên bản có thể dùng chung `List<OrderLine>` và `Map notes` **nếu các nhánh đó thực sự bất biến theo giá trị**. Chúng không thể dùng chung những object mutable mà caller khác có thể sửa.

### Nguyên tắc thứ nhất

> Cập nhật một lá trong cây bất biến thường cần **tạo lại các nút trên đường từ gốc đến lá**, nhưng **không nhất thiết sao chép lại mọi nhánh không thay đổi**.

Đây là ý tưởng nền của **path copying** và **structural sharing**.

## 3. Ba loại thao tác thường bị gọi chung là “copy”

| Loại | Thao tác | Điều được bảo vệ | Điều không được bảo vệ |
| --- | --- | --- | --- |
| **Shallow copy** | `new ArrayList<>(source)` | Cấu trúc list độc lập | Object phần tử vẫn chia sẻ |
| **Deep copy** | Tạo lại cả graph mutable liên quan | Có thể cách ly alias mutable sâu | Phức tạp với vòng tham chiếu, identity và tài nguyên |
| **Path copy** | Tạo lại các nút dọc đường cập nhật | Giữ bản cũ và tạo bản mới khi các node bất biến | Không an toàn nếu node chia sẻ có thể bị sửa |

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

final class MutableLine {
    int quantity;

    MutableLine(int quantity) {
        this.quantity = quantity;
    }
}

MutableLine line = new MutableLine(2);
List<MutableLine> original =
    new ArrayList<>(List.of(line));

List<MutableLine> shallow =
    new ArrayList<>(original);

line.quantity = 9;

System.out.println(shallow.get(0).quantity); // 9
```

`shallow` là List mới, nhưng phần tử `MutableLine` vẫn **cùng object**. Việc copy vỏ collection không tự tạo bất biến sâu.

### Đừng deep-copy theo phản xạ

Với một cây đã gồm toàn value object immutable, sao chép **toàn bộ** các nhánh chỉ để cập nhật một lá có thể lãng phí. Path copying giữ bất biến mà không cần tạo lại mọi object con. Cách thực hiện cụ thể phụ thuộc loại cấu trúc và contract của nó.

## 4. Mô hình record nhỏ để nhìn rõ đường cập nhật

Trong các đoạn ví dụ ngắn, ta giả định ba record sau:

```java
record Address(
    String street,
    String city,
    String postalCode) {}

record Customer(
    String id,
    Address address) {}

record Order(
    String id,
    Customer customer,
    String status) {}
```

Đây là **mô hình tối giản để giải thích cú pháp**. Nó chưa có validation/null checks; chương trình đầy đủ ở phần sau sẽ có bất biến miền và snapshot collection.

### Cách làm mutable mà ta muốn tránh

```java
// Không có setter trong record:
// order.customer().address().setCity("Đà Nẵng");
```

Record tạo các component field private/final và accessor; nó không cung cấp setter cho component.

### Tạo lại đầy đủ đường đi

```java
static Order changeCity(Order old, String city) {
    Address oldAddress =
        old.customer().address();

    Address newAddress = new Address(
        oldAddress.street(),
        city,
        oldAddress.postalCode()
    );

    Customer newCustomer = new Customer(
        old.customer().id(),
        newAddress
    );

    return new Order(
        old.id(),
        newCustomer,
        old.status()
    );
}
```

Mô hình rõ:

- `Address` mới chứa `city` mới.
- `Customer` mới trỏ tới `Address` mới.
- `Order` mới trỏ tới `Customer` mới.
- `Order` cũ **không bị sửa**.
- Các String không thay đổi có thể được chia sẻ vì String immutable.

### Tại sao không chỉ tạo Address?

Nếu `Customer` chứa `final Address address`, ta không thể thay reference bên trong Customer cũ. Để `Order` mới nhìn thấy Address mới, phải dựng Customer mới, rồi dựng Order mới.

## 5. Điểm yếu của constructor lồng nhau viết thủ công

Một cách viết ngắn nhưng khó review:

```java
static Order changeCity(Order o, String city) {
    return new Order(
        o.id(),
        new Customer(
            o.customer().id(),
            new Address(
                o.customer().address().street(),
                city,
                o.customer().address().postalCode()
            )
        ),
        o.status()
    );
}
```

Với ba cấp, code còn đọc được. Nhưng khi `Order` có 15 trường, `Customer` có 12 trường và `Address` có 8 trường, người viết phải:

1. Lấy đúng giá trị của từng field không đổi.
2. Truyền đúng thứ tự constructor.
3. Không bỏ sót validation hoặc giá trị mới được thêm vào schema.
4. Không lỡ truyền object mutable của nguồn vào value model.
5. Không vô tình sửa nhiều field khi chỉ muốn thay một field.
6. Tránh nhầm giữa `billingAddress` và `shippingAddress` khi cùng kiểu.
7. Duy trì biểu thức lồng nhau sau mỗi lần schema tiến hóa.

**Giới hạn không phải Java không thể làm**, mà là số lượng trách nhiệm dồn vào mỗi phép cập nhật thủ công làm tăng khả năng lỗi.

### Lỗi khó nhận ra: field cùng kiểu

Giả sử constructor nhận `street, city, postalCode` đều là String. Việc truyền nhầm vị trí:

```java
new Address(
    old.postalCode(),
    newCity,
    old.street()
);
```

vẫn **biên dịch**. Compiler chỉ thấy ba String đúng kiểu, không biết ý nghĩa nghiệp vụ đã đảo. Các domain record có tên, phương thức `withCity` và test bất biến giúp giảm rủi ro.

## 6. Xây API `withX` để đóng gói thao tác copy

Thay vì yêu cầu mọi caller biết constructor của từng cấp, ta đặt thao tác copy gần nơi sở hữu invariant:

```java
record Address(
    String street,
    String city,
    String postalCode) {

    Address withCity(String newCity) {
        return new Address(
            street,
            newCity,
            postalCode
        );
    }
}

record Customer(String id, Address address) {
    Customer withAddress(Address next) {
        return new Customer(id, next);
    }
}

record Order(String id, Customer customer, String status) {
    Order withCustomer(Customer next) {
        return new Order(id, next, status);
    }
}
```

Giờ phép cập nhật lồng nhau:

```java
static Order changeCity(Order old, String city) {
    Address address =
        old.customer().address().withCity(city);

    Customer customer =
        old.customer().withAddress(address);

    return old.withCustomer(customer);
}
```

Vẫn cần tạo lại các nút trên đường đi, nhưng:

- Caller không phải liệt kê các field không đổi.
- Constructor và validation của từng record vẫn được gọi.
- Khi schema thêm field, chủ sở hữu record chỉ cần sửa `withX` tương ứng.
- Trình tự biến đổi diễn đạt rõ **địa chỉ mới → khách hàng mới → đơn mới**.

**Lưu ý:** một phương thức `withCity` thủ công cũng phải được bảo trì khi thêm field vào `Address`. Ta **tập trung** trách nhiệm copy, chứ không loại bỏ hoàn toàn chi phí bảo trì.

## 7. Kiểm tra giá trị cũ và mới, không phụ thuộc identity

```java
Address initialAddress =
    new Address("12 Phố A", "Hà Nội", "100000");

Customer initialCustomer =
    new Customer("C-1", initialAddress);

Order initialOrder =
    new Order("O-1", initialCustomer, "DRAFT");

Order changed =
    changeCity(initialOrder, "Đà Nẵng");

System.out.println(
    initialOrder.customer().address().city()
); // Hà Nội

System.out.println(
    changed.customer().address().city()
); // Đà Nẵng
```

Điều cần kiểm tra là **hợp đồng giá trị**: bản cũ giữ Hà Nội, bản mới có Đà Nẵng, các field khác không đổi. Không nên dựa vào việc mọi nút mới/cũ có `==` khác nhau để suy luận về tính đúng: implementation có thể tái sử dụng giá trị khi không có thay đổi hoặc chia sẻ nút immutable.

### Trường hợp giá trị mới bằng giá trị cũ

Nếu `withCity("Hà Nội")` được gọi khi city đã là Hà Nội, có hai chính sách hợp lệ tùy API:

- Trả object mới nhưng `equals` với object cũ.
- Trả lại chính object cũ để tiết kiệm allocation.

Cả hai có thể giữ nghĩa bất biến. Khi dùng value object, caller nên dựa vào **equality theo giá trị**, không dựa vào identity để xem “có thay đổi hay không”, trừ khi API công bố riêng giao thức identity.

## 8. Record không mặc định bất biến sâu

Đổi một lớp mutable thành record chỉ khóa **tham chiếu component** ở mức record:

```java
import java.util.List;

record Customer(
    String id,
    List<String> tags) {}
```

Nếu caller truyền một `ArrayList` và giữ reference đến nó, caller vẫn có thể thêm/xóa tag sau khi tạo record. `final List<String> tags` không biến List thành immutable.

```java
import java.util.ArrayList;

ArrayList<String> source =
    new ArrayList<>(List.of("VIP"));

Customer customer =
    new Customer("C-1", source);

source.add("PRIORITY");

System.out.println(customer.tags());
// [VIP, PRIORITY]
```

Để có snapshot cấu trúc:

```java
record Customer(String id, List<String> tags) {
    Customer {
        id = java.util.Objects.requireNonNull(id);
        tags = List.copyOf(
            java.util.Objects.requireNonNull(tags)
        );
    }
}
```

`List.copyOf` không deep-copy phần tử mutable. Ở đây `String` là immutable, nên snapshot cấu trúc là đủ cho các tag. Với `List<MutableTag>` phải chuyển từng `MutableTag` thành `TagValue` bất biến trước.

## 9. Alias mutable khiến path copying trở thành ảo giác

Giả sử mỗi `Order` giữ `List<MutableLine>` và ta dùng lại danh sách này trong phiên bản mới:

```java
record OrderView(
    String id,
    List<MutableLine> lines) {}

List<MutableLine> raw =
    new java.util.ArrayList<>(
        List.of(new MutableLine(1))
    );

OrderView oldOrder =
    new OrderView("O-1", raw);

OrderView newOrder =
    new OrderView("O-1", oldOrder.lines());

raw.get(0).quantity = 99;

System.out.println(
    oldOrder.lines().get(0).quantity
); // 99

System.out.println(
    newOrder.lines().get(0).quantity
); // 99
```

Dù có hai instance record, cùng một bean mutable vẫn được chia sẻ. **Structural sharing chỉ an toàn cho những nút không thể bị sửa trong phạm vi quan sát**.

### Đặt ranh giới bất biến trước khi cập nhật

```text
[SDK / ORM mutable data]
          |
          v
[Validate + snapshot toàn các trường cần]
          |
          v
[Immutable OrderValue graph]
          |
          v
[Path copying update]
          |
          v
[New Immutable OrderValue]
```

Sau boundary, path copy có thể tái sử dụng nhánh không đổi mà không sợ một alias ngoài sửa chúng. Trước boundary, “copy vài reference” không đủ nếu tham chiếu hướng tới object mutable.

## 10. Sao chép List: chỉ thay phần tử cần cập nhật

Giả sử một `Order` có `List<OrderLine>`, các dòng hàng là value records bất biến:

```java
record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents) {

    OrderLine withQuantity(int nextQuantity) {
        return new OrderLine(
            sku,
            nextQuantity,
            unitPriceCents
        );
    }
}
```

Ví dụ này tạm bỏ validation để tập trung vào thuật toán; phần lab cuối bài đưa validation vào constructor.

### Phương án cơ bản: copy List rồi thay một vị trí

```java
import java.util.ArrayList;
import java.util.List;

static List<OrderLine> changeQuantityAt(
        List<OrderLine> current,
        int index,
        int newQuantity) {

    ArrayList<OrderLine> copy =
        new ArrayList<>(current);

    OrderLine before = copy.get(index);
    copy.set(
        index,
        before.withQuantity(newQuantity)
    );

    return List.copyOf(copy);
}
```

Những điểm cần hiểu:

1. `new ArrayList<>(current)` sao chép **cấu trúc** của List.
2. `copy.set` thay một **reference trong bản copy**, không thay List gốc.
3. `withQuantity` tạo một `OrderLine` mới, không sửa line cũ.
4. `List.copyOf(copy)` trả List không sửa cấu trúc.
5. Các `OrderLine` không bị đụng đến có thể được chia sẻ giữa hai List vì chúng bất biến.

Chính sách index sai trong ví dụ là exception `IndexOutOfBoundsException` của List; tùy nghiệp vụ có thể cần một lỗi có ý nghĩa hơn.

### Không dùng cách này nếu line chứa bean mutable

Nếu `OrderLine` chứa một `Date` hoặc `List<MutableTax>` bị sửa qua alias khác, chỉ thay một phần tử và chia sẻ các phần tử còn lại chưa bảo đảm bất biến sâu.

## 11. Cập nhật theo ID thay vì index: ý nghĩa nghiệp vụ rõ hơn

Trong API nghiệp vụ, người dùng thường chọn dòng hàng bằng `sku` hoặc ID chứ không bằng “vị trí 3 trong List”.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

static List<OrderLine> changeQuantity(
        List<OrderLine> current,
        String targetSku,
        int nextQuantity) {

    Objects.requireNonNull(current, "current");
    Objects.requireNonNull(targetSku, "targetSku");

    if (nextQuantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    List<OrderLine> updated =
        new ArrayList<>(current.size());

    boolean found = false;
    for (OrderLine line : current) {
        if (line.sku().equals(targetSku)) {
            if (found) {
                throw new IllegalArgumentException(
                    "Duplicate SKU in input"
                );
            }
            updated.add(line.withQuantity(nextQuantity));
            found = true;
        } else {
            updated.add(line);
        }
    }

    if (!found) {
        throw new IllegalArgumentException(
            "Unknown SKU: " + targetSku
        );
    }

    return List.copyOf(updated);
}
```

Trong thực tế nên validate **SKU duy nhất** ngay khi tạo Order để thuật toán không phải lo duplicate ở từng lần cập nhật. Ví dụ trên cho thấy việc cập nhật theo ID có chính sách rõ cho **không tìm thấy** và **trùng khóa**.

### Không tùy tiện dùng `findFirst` rồi cập nhật

Nếu dữ liệu chứa hai dòng cùng SKU, cập nhật `findFirst` chỉ sửa một dòng có thể khiến trạng thái nghiệp vụ bất nhất. Hãy quyết định từ domain invariant rằng SKU có phải duy nhất hay có thể lặp theo option/lot.

## 12. Cập nhật Map lồng nhau theo khóa

Một giỏ hàng có thể giữ metadata dạng `Map<String,String>` như nguồn chiến dịch, mã kho hoặc ghi chú nghiệp vụ không nhạy cảm.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

static Map<String, String> withNote(
        Map<String, String> original,
        String key,
        String value) {

    Objects.requireNonNull(original);
    Objects.requireNonNull(key);
    Objects.requireNonNull(value);

    Map<String, String> copy =
        new HashMap<>(original);

    copy.put(key, value);

    return Map.copyOf(copy);
}
```

`Map.copyOf` tạo Map không sửa cấu trúc và từ chối key/value null. Map output không cam kết iteration order nghiệp vụ.

### Ba trường hợp khác nhau

- **Thêm key:** bản mới có một entry mới.
- **Thay value của key đã có:** bản mới có value mới, bản cũ giữ value cũ.
- **Xóa key:** dùng bản copy rồi `remove(key)`, trả `Map.copyOf(copy)`.

Đây đều là phép biến đổi giá trị theo Map hiện tại.

### Nếu value là List hoặc bean mutable?

```java
Map<String, List<MutableLine>> nested = ...;
Map<String, List<MutableLine>> copy =
    Map.copyOf(nested);
```

Đoạn trên chỉ là minh họa về **mức copy**. `Map.copyOf` không deep-copy các List hay MutableLine. Nếu cần bất biến sâu, phải chuyển map value thành một kiểu immutable hợp lệ, ví dụ `Map<String,List<LineValue>>` sau khi snapshot từng List và từng phần tử.

## 13. Cập nhật List nằm trong Map

Xét `Map<String, List<OrderLine>>`: các dòng hàng được nhóm theo kho. Muốn thay số lượng một dòng trong kho `"HN"`, phải cập nhật:

```text
WarehouseMap
  -> Map entry "HN"
      -> List<OrderLine>
          -> OrderLine có SKU mục tiêu
```

Một cách diễn đạt trực tiếp:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

static Map<String, List<OrderLine>> updateWarehouseLine(
        Map<String, List<OrderLine>> byWarehouse,
        String warehouse,
        String sku,
        int quantity) {

    Objects.requireNonNull(byWarehouse);
    Objects.requireNonNull(warehouse);

    List<OrderLine> before =
        byWarehouse.get(warehouse);

    if (before == null) {
        throw new IllegalArgumentException(
            "Unknown warehouse: " + warehouse
        );
    }

    List<OrderLine> updated =
        changeQuantity(before, sku, quantity);

    Map<String, List<OrderLine>> copy =
        new HashMap<>(byWarehouse);

    copy.put(warehouse, updated);

    return Map.copyOf(copy);
}
```

Chúng ta tạo lại:

1. `OrderLine` được thay.
2. List chứa nó.
3. Map bên ngoài.

Các List của kho khác có thể được chia sẻ **nếu** chúng là List immutable của OrderLine immutable. Đây là ví dụ rất rõ về **path copying xuyên List và Map**.

### Thiết kế bằng cấu trúc phù hợp

Nếu số lượng kho lớn, Map được copy mỗi lần, chi phí cấu trúc có thể đáng kể. Một persistent hash map trie hoặc cơ chế cập nhật theo command/transaction có thể phù hợp, nhưng chỉ khi tính đúng và workload chứng minh sự cần thiết.

## 14. Lỗi sao chép thủ công: bỏ sót field khi schema tiến hóa

Giả sử kiểu ban đầu:

```java
record Shipment(
    String id,
    String address,
    int priority) {

    Shipment withAddress(String next) {
        return new Shipment(id, next, priority);
    }
}
```

Sau vài tháng, thêm field `insured`:

```java
record Shipment(
    String id,
    String address,
    int priority,
    boolean insured) {}
```

Nếu mọi nơi trong ứng dụng đều gọi constructor trực tiếp để “copy object rồi sửa address”, tất cả nơi đó phải được cập nhật. Java giúp phát hiện các constructor sai **số lượng tham số**, nhưng nếu có overload/builder với mặc định, lỗi bỏ sót có thể **vẫn biên dịch** và làm mất dữ liệu.

### “Bảo toàn field không đổi” là một invariant

Với operation `withAddress`, hợp đồng phải là:

\[
new.address = requestedAddress
\]

và với mọi field khác:

\[
new.field = old.field.
\]

Điều này bao gồm cả field mới được thêm vào schema.

**Giảm rủi ro:** đặt phương thức cập nhật ở gần nơi định nghĩa type, dùng validation trung tâm, các test bảo toàn field và hạn chế số call site trực tiếp tự dựng lại object lồng nhau.

## 15. Lỗi sao chép thủ công: cập nhật nhầm nhánh có cùng kiểu

Đơn hàng có hai địa chỉ:

```java
record Checkout(
    Address billingAddress,
    Address shippingAddress) {}
```

Một dòng dùng nhầm accessor:

```java
// Sai nghiệp vụ: định cập nhật shipping nhưng lấy billing.
Checkout changed = new Checkout(
    checkout.billingAddress(),
    checkout.billingAddress().withCity("Huế")
);
```

Code vẫn có đúng kiểu `Address`, nhưng đã **ghi đè shippingAddress bằng bản sao của billingAddress**, đánh mất street/postalCode shipping cũ.

Cách đặt API rõ hơn:

```java
record Checkout(
    Address billingAddress,
    Address shippingAddress) {

    Checkout withShippingCity(String city) {
        return new Checkout(
            billingAddress,
            shippingAddress.withCity(city)
        );
    }
}
```

Bài học: **type checker bảo vệ kiểu, không tự bảo vệ danh tính nhánh miền** khi hai trường dùng cùng một kiểu dữ liệu. Test phải khẳng định mọi field của billing và những field shipping không thay đổi đều được bảo toàn.

## 16. Lỗi sao chép thủ công: phá invariant giữa nhiều trường

Một mô hình đơn hàng có thể giữ cả `lines` và `totalCents`:

```java
record OrderSummary(
    List<OrderLine> lines,
    long totalCents) {}
```

Nếu chỉ copy List với một quantity mới nhưng giữ `totalCents` cũ, hai field trở nên **không nhất quán**.

```java
// Rủi ro: total được copy từ phiên bản cũ.
OrderSummary changed = new OrderSummary(
    updatedLines,
    original.totalCents()
);
```

### Ba lựa chọn thiết kế

1. **Không lưu field dẫn xuất**: tính total từ lines khi cần; đổi lại có chi phí tính.
2. **Tính lại field dẫn xuất khi cập nhật**: constructor/factory kiểm tra tổng tương ứng.
3. **Lưu cache có quy tắc invalidation**: dùng khi đo hiệu năng cho thấy cần, nhưng phải quản lý đúng thread safety và ownership.

Đối với dữ liệu tài chính, dùng kiểu số và chính sách làm tròn/overflow phù hợp. `Math.multiplyExact`/`Math.addExact` giúp phát hiện tràn `long`, nhưng không thay quy tắc tiền tệ, thuế và đơn vị.

## 17. Hai cấp khác nhau của “nhất quán”

Khi thiết kế cập nhật lồng nhau, cần phân biệt:

- **Tính nhất quán nội bộ của value object**: ví dụ SKU không trùng, quantity dương, tổng bằng dữ liệu nguồn.
- **Tính nhất quán với hệ thống bên ngoài**: dữ liệu đã lưu có version hiện hành không, tồn kho có đủ tại thời điểm ghi không.

Một `OrderValue` immutable có thể tự duy trì invariant nội bộ, nhưng nó có thể là **snapshot stale** của database.

```mermaid
flowchart LR
  A["[R] Load DB version 7"] --> B["[V] OrderSnapshot v7"]
  B --> C["[P] withQuantity / decide"]
  C --> D["[V] Proposed order v7"]
  D --> E["[W] Save if current version 7"]
  E --> F{"[C] Version match?"}
  F -->|Có| G["Commit version 8"]
  F -->|Không| H["Conflict / re-read"]
```

**Không nhầm:** cập nhật immutable object trong RAM **không phải transaction DB**. Muốn tránh lost update ở nhiều request, cần giao thức ghi có điều kiện nguyên tử/transaction phù hợp.

## 18. Cập nhật theo nghiệp vụ thay vì expose đường copy tùy ý

Một method `withLines(List<OrderLine> lines)` rất tổng quát, nhưng caller có thể truyền:

- Line có quantity không hợp lệ.
- Hai line cùng SKU.
- Danh sách chứa null.
- Dữ liệu đã tính sẵn `totalCents` nhưng không cập nhật đồng bộ.
- Một object con mutable chưa snapshot.

Thay vì cho mọi caller tạo bất kỳ trạng thái nào, domain có thể cung cấp các thao tác có tên:

```java
Basket changeQuantity(String sku, int newQuantity);
Basket addLine(OrderLine line);
Basket removeLine(String sku);
Basket changeShippingCity(String nextCity);
```

Các chữ ký này là **phác thảo API**, không phải phương thức Java SE có sẵn. Ý tưởng là:

1. Caller nói **định làm gì** thay vì **tự dàn dựng toàn bộ object graph**.
2. Domain tự bảo vệ invariant ở mỗi cập nhật.
3. Không cần tái tạo các field không đổi ở mọi call site.
4. Đường đi copy được đóng gói và có thể thay implementation mà không đổi use case.

Nếu cần một API cập nhật tổng quát, hãy quy định cụ thể những path được hỗ trợ và validation đi kèm, không chấp nhận một chuỗi path bất kỳ từ client rồi dùng reflection sửa field tùy ý.

## 19. Một cập nhật thuần có thể hợp thành nhiều bước

Với các kiểu value bất biến, cập nhật hai thuộc tính có thể biểu diễn như một chuỗi biến đổi:

```java
Order original = ...; // Giá trị ban đầu bất biến.

Order next = original
    .withCustomer(
        original.customer().withAddress(
            original.customer().address().withCity("Huế")
        )
    )
    .withStatus("CONFIRMED");
```

Đoạn trên **chỉ minh họa API**: `withStatus` chưa được định nghĩa ở các record tối giản trước, nên không phải snippet độc lập để biên dịch.

Điều quan trọng về mặt mô hình:

\[
update_2(update_1(x))
\]

là một chuỗi phép biến đổi **giá trị → giá trị**. Mỗi bước có thể được test độc lập; cả chuỗi không cần sửa `x`.

### Nhưng thứ tự cập nhật có thể quan trọng

Nếu thao tác A giảm số lượng rồi thao tác B xóa dòng khi quantity bằng 0, hai phép biến đổi không nhất thiết giao hoán:

\[
A(B(x)) \ne B(A(x)).
\]

Tính thuần cho phép suy luận cục bộ, **không có nghĩa các phép cập nhật nghiệp vụ được đổi thứ tự tùy ý**. Cần phân biệt:

- **Hợp thành:** kết quả của bước trước làm đầu vào bước sau.
- **Giao hoán:** đổi thứ tự hai bước mà vẫn cùng kết quả.
- **Idempotent:** áp dụng một phép nhiều lần không đổi kết quả sau lần đầu.
- **Kết hợp:** cách nhóm các bước hoặc phép gộp không đổi kết quả theo luật tương ứng.

Mỗi luật phải được chứng minh theo domain và cách xử lý lỗi; không suy từ việc dùng record hoặc lambda.

## 20. Giữ phiên bản cũ không đồng nghĩa bảo toàn mọi thay đổi đồng thời

Một cập nhật lồng nhau trên dữ liệu immutable trong RAM có thể tạo hai phiên bản độc lập:

```text
           Snapshot S(version 7)
                  /         \
                 /           \
      Update A: city       Update B: quantity
               /             \
              v               v
           S_A                S_B
```

Cả `S_A` và `S_B` đều giữ các field khác giống `S`. Nhưng nếu chọn **ghi đè toàn bộ** `S_B` lên `S_A`, thay đổi city của A có thể bị mất.

### Lost update ở lớp persistence

```text
Request A reads v7
Request B reads v7
A makes S_A (new address)
B makes S_B (new quantity)
A writes S_A as v8
B writes S_B unconditionally as v9
→ Address mới của A có thể bị ghi đè bằng address từ v7.
```

Immutability không giải quyết sự cạnh tranh giữa writer. Cần:

- **Optimistic locking**: ghi có điều kiện theo expected version trong DB.
- Hoặc transaction/lock phù hợp tại nơi lưu trữ.
- Khi conflict, quyết định **báo lỗi, đọc lại và tính lại**, hoặc merge theo luật nghiệp vụ đã xác định.
- Nếu retry, xử lý idempotency và tình huống outcome chưa rõ.

**Không tự merge** hai cập nhật bằng cách “lấy field nào nhìn mới hơn” khi các phép biến đổi có thể phụ thuộc nhau (ví dụ phí giao hàng phụ thuộc địa chỉ).

## 21. Cập nhật AtomicReference: callback có thể chạy lại

Với state trong bộ nhớ của **một tiến trình JVM**, `AtomicReference` có thể quản lý việc thay snapshot:

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Balance> balance =
    new AtomicReference<>(new Balance(1000L));

Balance updated = balance.updateAndGet(
    current -> current.deposit(500L)
);
```

Ở đây giả định `Balance` là record bất biến với phương thức `deposit` tạo giá trị mới như mẫu:

```java
record Balance(long cents) {
    Balance deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Balance(Math.addExact(cents, amount));
    }
}
```

`updateAndGet` có thể **gọi lại updater khi compare-and-set chưa thành công** do thread khác cập nhật. Vì vậy updater cần **side-effect-free** và trả kết quả dựa trên snapshot mà nó nhận.

### Không đặt email/log bắt buộc trong updater

```java
// Có rủi ro lặp hiệu ứng nếu CAS retry:
// balance.updateAndGet(current -> {
//     emailSender.send("Balance changed");
//     return current.deposit(500L);
// });
```

Một lần update thành công có thể tương ứng **nhiều lần chạy callback**. Tầng ngoài cần kiểm soát hiệu ứng sau khi có kết quả thành công và cân nhắc yêu cầu exactly-once/idempotency nếu tương tác hệ thống khác.

### Phạm vi bảo đảm

`AtomicReference` không cung cấp transaction bền vững giữa nhiều service, database hay broker. Nó cũng không tự giải quyết nghiệp vụ trong đó hai bản cập nhật cần kiểm tra thêm một tập state bên ngoài.

## 22. Lens: diễn đạt “đọc một phần và thay một phần” bằng hàm

Trong lập trình hàm, một **lens** là mô hình của cặp thao tác với một phần dữ liệu lồng nhau:

- `get : S → A` lấy một phần `A` từ cấu trúc `S`.
- `set : (S,A) → S` tạo cấu trúc `S` mới với phần `A` được thay.

Lens hữu ích khi ta thường xuyên cần đi qua những đường lồng nhau như `order.customer.address.city`.

Một ví dụ khái niệm Java 17 (độc lập với domain cụ thể):

```java
import java.util.function.BiFunction;
import java.util.function.Function;

record Lens<S, A>(
        Function<S, A> get,
        BiFunction<S, A, S> set) {

    S modify(S source, Function<A, A> change) {
        A before = get.apply(source);
        A after = change.apply(before);
        return set.apply(source, after);
    }

    <B> Lens<S, B> then(Lens<A, B> inner) {
        return new Lens<>(
            source -> inner.get().apply(get.apply(source)),
            (source, replacement) -> {
                A before = get.apply(source);
                A after = inner.set().apply(
                    before,
                    replacement
                );
                return set.apply(source, after);
            }
        );
    }
}
```

Nếu có lens `Order → Customer`, `Customer → Address` và `Address → String city`, ta có thể **hợp thành lens** để cập nhật thành phố mà không viết một chuỗi constructor tại mỗi call site.

### Ba luật lens cơ bản

Trong mô hình lens hợp lệ với dữ liệu miền và phép equality phù hợp:

1. **Get–Put:** đặt lại đúng giá trị vừa đọc không đổi cấu trúc theo giá trị.
2. **Put–Get:** sau khi đặt `a`, đọc lại được `a` (hoặc dạng đã chuẩn hóa theo hợp đồng).
3. **Put–Put:** đặt `a` rồi `b` tương đương chỉ đặt `b`.

Viết gần dạng toán học:

\[
set(s,get(s)) = s
\]

\[
get(set(s,a)) = a
\]

\[
set(set(s,a),b) = set(s,b).
\]

### Khi luật lens không áp dụng nguyên dạng

Nếu setter có validation có thể từ chối giá trị hoặc normalize (ví dụ chuyển city về dạng viết hoa), `Put–Get` cần điều chỉnh theo **miền và canonicalization**. Nếu setter còn sửa field dẫn xuất khác, phải đánh giá nghĩa của `Get–Put` theo cấu trúc hợp lệ.

Một lens **không thể tự bảo đảm** state ngoài bất biến, tránh stale update, transaction hay code không ném exception. Đây là abstraction cho **hợp thành phép cập nhật giá trị**, không phải hệ quản lý trạng thái phân tán.

## 23. Lựa chọn API: `withX`, lens, builder hay domain command?

| Cách tiếp cận | Phù hợp khi | Rủi ro/đánh đổi |
| --- | --- | --- |
| `withCity`/`withCustomer` | Model tương đối nhỏ, thao tác rõ | Phải bảo trì method copy khi schema đổi |
| Domain method `changeShippingCity` | Cần bảo vệ quy tắc nghiệp vụ | Cần thiết kế tên và invariant rõ |
| Generic lens/optic | Nhiều cập nhật lồng nhau thường xuyên | Abstraction/generic khó học, có thể dài stack trace |
| Builder → immutable value | Tạo/cập nhật nhiều field cùng lúc | Dễ quên validate hoặc default nếu builder lỏng |
| Persistent collection | Cập nhật lớn/thường xuyên, giữ nhiều version | Cần thư viện/cấu trúc phù hợp |
| Mutable aggregate trong transaction | ORM hay framework có lifecycle mutation | Ownership, concurrency, lazy I/O phải kiểm soát |
| Command/event | Cần diễn đạt ý định thay đổi, audit/replay | Cần xử lý ordering, idempotency, version |

**Không có yêu cầu mọi code Java phải dùng lens.** Nếu chỉ có một hoặc hai cấp lồng nhau, các phương thức `withX` hoặc một domain method rõ có thể dễ đọc và bảo trì hơn nhiều.

Chọn abstraction theo **tần suất thay đổi cấu trúc và nhu cầu kiểm tra invariant**, không theo mức độ “functional” của tên thư viện.

## 24. Optional và đường dẫn có thể vắng mặt

Không phải mọi cập nhật lồng nhau đều đi qua các node luôn tồn tại. Giả sử `Order` có một địa chỉ phụ tùy chọn.

```java
record Preferences(
    java.util.Optional<Address> secondaryAddress) {}
```

Muốn cập nhật city của địa chỉ phụ phải trả lời trước:

- Nếu không có địa chỉ, **không làm gì**?
- Hay **tạo địa chỉ mới** với field mặc định được định nghĩa?
- Hay **báo lỗi** vì không có đối tượng mục tiêu?

Một phương thức có hợp đồng rõ là:

```java
static Preferences changeSecondaryCity(
        Preferences preferences,
        String city) {

    Address before = preferences.secondaryAddress()
        .orElseThrow(() ->
            new IllegalArgumentException(
                "Missing secondary address"
            )
        );

    return new Preferences(
        java.util.Optional.of(before.withCity(city))
    );
}
```

Đoạn trên dùng `Address.withCity` ở ví dụ trước.

### Vì sao không dùng mặc định tùy tiện?

Nếu tự tạo `new Address("", city, "")`, ta có thể đưa giá trị không hợp lệ vào miền chỉ để ép một đường copy hoàn tất. Đối với các object bắt buộc có street/postal code, lựa chọn đúng thường là lỗi có kiểu hoặc yêu cầu caller cung cấp đầy đủ dữ liệu.

### `Optional.map` không đồng nghĩa chỉ có phép cập nhật thuần

`preferences.secondaryAddress().map(this::updateRemoteAddress)` vẫn có thể gọi I/O nếu callback có hiệu ứng. `Optional` chỉ biểu diễn ngữ cảnh có/không có giá trị; nó không bảo đảm callback thuần.

## 25. Partial update và phân biệt “không đổi” với “xóa”

Một request PATCH có thể gửi:

```json
{
  "shippingCity": null
}
```

Nhưng null có thể có nhiều nghĩa:

1. **Không gửi field**, giữ city hiện tại.
2. **Gửi null**, yêu cầu xóa city.
3. **Gửi null**, lỗi vì city là bắt buộc.

Nếu dùng một `String shippingCity` duy nhất và không lưu thông tin field có xuất hiện hay không, có thể không phân biệt được các trường hợp này.

### Mô hình hóa ý định cập nhật

Có thể dùng một kiểu đóng:

```java
sealed interface FieldUpdate<T> {
    record Keep<T>() implements FieldUpdate<T> {}
    record SetTo<T>(T value) implements FieldUpdate<T> {}
    record Clear<T>() implements FieldUpdate<T> {}
}
```

Trong domain có city bắt buộc, `Clear` có thể bị từ chối. Với email phụ, `Clear` có thể mang nghĩa hợp lệ.

**Điểm quan trọng:** `Optional<T>` thích hợp biểu diễn có/không có **giá trị**, nhưng không đủ mặc định để phân biệt “field không được gửi” với “người dùng muốn xóa field” khi cả hai đều được mã hóa thành empty/null.

### Ranh giới bảo mật

Không nhận arbitrary property path từ client rồi tự cập nhật các field như `role`, `ownerId`, `approved`. Một API update nên có allowlist field và kiểm tra phân quyền theo domain. Sự bất biến của record không thay thế validation/authorization.

## 26. Derived data: tránh giữ hai nguồn sự thật

Một model có:

```java
record Cart(
    List<OrderLine> lines,
    long totalCents) {}
```

chứa cả dữ liệu gốc và tổng dẫn xuất. Nếu mỗi cập nhật `lines` bắt buộc nhớ tạo lại `totalCents`, logic dễ sai.

Một mô hình khác:

```java
record Cart(List<OrderLine> lines) {
    Cart {
        lines = List.copyOf(lines);
    }

    long totalCents() {
        long sum = 0L;

        for (OrderLine line : lines) {
            long amount = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            sum = Math.addExact(sum, amount);
        }

        return sum;
    }
}
```

Với `OrderLine` có giá trị ổn định, total luôn được tính từ dữ liệu cùng phiên bản. Đổi lại, mỗi lần gọi có thể duyệt toàn List.

### Nếu phải cache total

Có thể tính total một lần trong constructor, nhưng nếu giữ cả hai cần bảo đảm constructor **luôn** tính lại/validate field dẫn xuất. Nếu dùng lazy cache mutable, đó là một chi tiết có state cần đánh giá concurrency, visibility và rò rỉ.

**Trade-off:** ít nguồn sự thật hơn giúp correctness; tính lại nhiều lần có chi phí. Hãy quyết định bằng số đo và hợp đồng, không bằng “cứ copy thêm field là đủ”.

## 27. Chi phí cập nhật lồng nhau và giới hạn của List/Map Java SE

Với một đường cập nhật độ sâu \(d\), số node được tạo lại phụ thuộc cấu trúc:

- Với các record nhỏ: thường tạo lại khoảng các node trên đường đi, \(O(d)\) đối tượng.
- Với `ArrayList` copy: việc sao chép cấu trúc List gồm \(n\) phần tử có chi phí \(O(n)\).
- Với `HashMap` copy: sao chép map có chi phí theo kích thước map.
- Nếu mỗi cập nhật copy nhiều List/Map ở các cấp, chi phí có thể gần tổng kích thước các collection dọc đường đi.
- Nếu cập nhật hàng nghìn lần và lần nào cũng copy List ngày càng lớn, tổng chi phí có thể tăng rất nhanh.

### Ví dụ bất lợi

```java
List<Integer> values = List.of();

for (int i = 0; i < 10_000; i++) {
    var next = new java.util.ArrayList<>(values);
    next.add(i);
    values = List.copyOf(next);
}
```

Mỗi bước copy nhiều phần tử của phiên bản trước; đây **không phải** chiến lược tốt để dựng một List lớn.

### Builder mutable cục bộ

```java
var builder = new java.util.ArrayList<Integer>();

for (int i = 0; i < 10_000; i++) {
    builder.add(i);
}

List<Integer> result = List.copyOf(builder);
```

Dùng accumulator local rồi freeze một lần có thể giảm copy, miễn `builder` không escape trong khi đang được sửa và các phần tử đáp ứng yêu cầu immutable của kết quả.

### Đừng khẳng định chi phí chỉ là \(O(d)\) khi dùng `List.copyOf`

**Path copying trên cây persistent** có thể chỉ tạo node dọc đường đi, nhưng **path copying bằng ArrayList/HashMap thông thường** vẫn phải copy toàn bộ cấu trúc của collection ở cấp được thay. Thuật ngữ giống nhau không đảm bảo độ phức tạp giống nhau.

## 28. Persistent structures: structural sharing thay vì copy toàn collection

Các cấu trúc như persistent vector trie hoặc hash array mapped trie (HAMT) tổ chức dữ liệu thành các node để khi cập nhật một phần tử, có thể tạo lại một số node trên đường đi và dùng chung phần còn lại.

```text
Version A (old)
  Root A
    ├── Branch 1 ---- Item 1, Item 2
    ├── Branch 2 ---- Item 3, Item 4
    └── Branch 3 ---- Item 5, Item 6

Version B (new)
  Root B
    ├── Branch 1 ---- shared (không đổi)
    ├── Branch 2' --- Item 3, Item 4'
    └── Branch 3 ---- shared (không đổi)
```

**Structural sharing** có thể giảm chi phí so với copy cả collection, nhưng phụ thuộc loại cấu trúc, kích thước node, pattern truy cập và implementation.

### Điều kiện tiên quyết

Những node được chia sẻ phải có contract **không bị sửa**. Nếu một phần tử của cấu trúc persistent là `MutableBean` mà caller khác giữ alias, cả phiên bản A và B vẫn quan sát bean thay đổi.

### Không có cấu trúc tối ưu cho mọi workload

| Nhu cầu | Lựa chọn thường đáng xem xét | Điểm phải đo |
| --- | --- | --- |
| Dựng một tập dữ liệu một lần | Mutable builder cục bộ → immutable snapshot | Allocation và thời gian dựng |
| Ít cập nhật, nhiều đọc | `List.copyOf`/record thuần | Đơn giản và footprint |
| Cập nhật thường xuyên, giữ nhiều version | Persistent vector/map | Update cost, random access, GC |
| Truy cập theo ID, cập nhật một phần tử | Map/Index phù hợp | Lookup, consistency, memory |
| Dữ liệu DB rất lớn | Conditional update/projection tại DB | Transaction, query, pagination |
| Data pipeline streaming lớn | Xử lý chunk/batch ở boundary | Peak RAM, resource lifecycle |

Bài này không yêu cầu cài thư viện mới; mục tiêu là **nhận ra giới hạn của cách copy thủ công** và biết khi nào cần cấu trúc phù hợp.

## 29. Chương trình Java 17 hoàn chỉnh: Order lồng nhau bất biến

Phần thực hành này có thể đặt trong file `NestedImmutableUpdateLab.java`, chạy trên Java 17+. Nó chứng minh:

1. `Address`, `Customer`, `OrderLine` và `Order` đều có hợp đồng giá trị.
2. `Order` snapshot `List` và `Map` ngay trong constructor.
3. `changeCustomerCity` tạo lại `Address → Customer → Order`.
4. `changeQuantity` chỉ thay dòng có SKU mục tiêu, giữ các dòng khác bất biến.
5. `withNote` tạo Map mới.
6. `Order` cũ luôn giữ nguyên giá trị sau cập nhật.
7. Version **được giữ nguyên** khi tạo một proposal trong RAM; chỉ adapter lưu trữ mới có quyền xác nhận và tăng version khi commit.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class NestedImmutableUpdateLab {

    record Address(
            String street,
            String city,
            String postalCode) {

        Address {
            street = requireText(street, "street");
            city = requireText(city, "city");
            postalCode = requireText(
                postalCode, "postalCode"
            );
        }

        Address withCity(String newCity) {
            return new Address(
                street,
                newCity,
                postalCode
            );
        }
    }

    record Customer(
            String id,
            String email,
            Address address) {

        Customer {
            id = requireText(id, "customer id");
            email = requireText(email, "email");
            Objects.requireNonNull(address, "address");
        }

        Customer withAddress(Address newAddress) {
            return new Customer(id, email, newAddress);
        }

        Customer withCity(String city) {
            return withAddress(address.withCity(city));
        }
    }

    record OrderLine(
            String sku,
            int quantity,
            long unitPriceCents) {

        OrderLine {
            sku = requireText(sku, "sku");

            if (quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }

        OrderLine withQuantity(int next) {
            return new OrderLine(sku, next, unitPriceCents);
        }

        long amountCents() {
            return Math.multiplyExact(
                unitPriceCents,
                (long) quantity
            );
        }
    }

    record Order(
            String id,
            long version,
            Customer customer,
            List<OrderLine> lines,
            Map<String, String> notes) {

        Order {
            id = requireText(id, "order id");
            if (version < 0) {
                throw new IllegalArgumentException(
                    "Negative version"
                );
            }
            Objects.requireNonNull(customer, "customer");

            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            notes = Map.copyOf(
                Objects.requireNonNull(notes, "notes")
            );

            Set<String> seen = new HashSet<>();
            for (OrderLine line : lines) {
                Objects.requireNonNull(line, "line");
                if (!seen.add(line.sku())) {
                    throw new IllegalArgumentException(
                        "Duplicate SKU: " + line.sku()
                    );
                }
            }

            for (var entry : notes.entrySet()) {
                requireText(entry.getKey(), "note key");
                Objects.requireNonNull(
                    entry.getValue(), "note value"
                );
            }
        }

        Order withCustomer(Customer next) {
            return new Order(
                id, version, next, lines, notes
            );
        }

        Order changeCustomerCity(String newCity) {
            return withCustomer(
                customer.withCity(newCity)
            );
        }

        Order changeQuantity(
                String targetSku,
                int nextQuantity) {

            targetSku = requireText(targetSku, "sku");
            if (nextQuantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }

            ArrayList<OrderLine> changed =
                new ArrayList<>(lines.size());

            boolean found = false;
            for (OrderLine line : lines) {
                if (line.sku().equals(targetSku)) {
                    changed.add(
                        line.withQuantity(nextQuantity)
                    );
                    found = true;
                } else {
                    changed.add(line);
                }
            }

            if (!found) {
                throw new IllegalArgumentException(
                    "Unknown SKU: " + targetSku
                );
            }

            return new Order(
                id, version, customer, changed, notes
            );
        }

        Order withNote(String key, String value) {
            key = requireText(key, "note key");
            Objects.requireNonNull(value, "note value");

            HashMap<String, String> changed =
                new HashMap<>(notes);
            changed.put(key, value);

            return new Order(
                id, version, customer, lines, changed
            );
        }

        Order withoutNote(String key) {
            key = requireText(key, "note key");

            if (!notes.containsKey(key)) {
                // Không có key: giữ nguyên giá trị hiện tại.
                return this;
            }

            HashMap<String, String> changed =
                new HashMap<>(notes);
            changed.remove(key);

            return new Order(
                id, version, customer, lines, changed
            );
        }

        Order addLine(OrderLine newLine) {
            Objects.requireNonNull(newLine, "newLine");

            ArrayList<OrderLine> changed =
                new ArrayList<>(lines);
            changed.add(newLine);

            // Constructor kiểm tra SKU trùng.
            return new Order(
                id, version, customer, changed, notes
            );
        }

        long totalCents() {
            long total = 0L;
            for (OrderLine line : lines) {
                total = Math.addExact(
                    total,
                    line.amountCents()
                );
            }
            return total;
        }
    }

    private static String requireText(
            String text,
            String field) {
        Objects.requireNonNull(text, field);
        String result = text.strip();
        if (result.isEmpty()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return result;
    }

    public static void main(String[] args) {
        Address address = new Address(
            "12 Phố A", "Hà Nội", "100000"
        );

        Customer customer = new Customer(
            "C-1", "an@example.test", address
        );

        ArrayList<OrderLine> mutableLines =
            new ArrayList<>();
        mutableLines.add(
            new OrderLine("BOOK", 2, 15_000L)
        );
        mutableLines.add(
            new OrderLine("PEN", 1, 10_000L)
        );

        HashMap<String, String> mutableNotes =
            new HashMap<>();
        mutableNotes.put("source", "web");

        Order original = new Order(
            "O-1",
            7L,
            customer,
            mutableLines,
            mutableNotes
        );

        // Nguồn mutable đổi sau khi snapshot.
        mutableLines.clear();
        mutableNotes.put("source", "mobile");

        Order moved =
            original.changeCustomerCity("Đà Nẵng");

        Order changedQuantity =
            moved.changeQuantity("BOOK", 3);

        Order finalOrder =
            changedQuantity.withNote(
                "priority", "express"
            );

        System.out.println(
            original.customer().address().city()
        ); // Hà Nội

        System.out.println(
            finalOrder.customer().address().city()
        ); // Đà Nẵng

        System.out.println(original.totalCents()); // 40000
        System.out.println(finalOrder.totalCents()); // 55000

        System.out.println(
            original.notes().get("source")
        ); // web

        System.out.println(
            finalOrder.notes().get("source")
        ); // web

        System.out.println(
            finalOrder.notes().get("priority")
        ); // express

        System.out.println(original.version());   // 7
        System.out.println(finalOrder.version()); // 7
    }
}
```

### Tại sao chương trình này tạo được nhiều phiên bản giá trị?

- `Address` chỉ chứa String đã validate; không còn setter.
- `Customer` giữ `Address` bất biến.
- `OrderLine` chỉ chứa primitive/String và không sửa field.
- `Order` dùng `List.copyOf`/`Map.copyOf`; các phần tử Line và giá trị ghi chú là immutable.
- Các thao tác `change...` và `with...` dựng Order mới thay vì sửa Order hiện có.
- Những nhánh không đổi có thể được chia sẻ vì chúng bất biến.
- `totalCents` được tính từ List của **chính phiên bản** Order đang dùng.
- Version không được tăng trong pure function; adapter ghi sẽ xác nhận version khi commit.

### Giới hạn của ví dụ

- Nó xử lý **giá trị trong một JVM**, không có DB transaction thực.
- `List.copyOf`/`Map.copyOf` có thể tái sử dụng collection bất biến theo hợp đồng; không dựa vào identity.
- Vì ghi chú là `String`, Map không có vấn đề mutable value. Nếu đổi sang `Map<String,MutableNote>`, cần xét lại bất biến sâu.
- Nguồn đầu vào không được sửa đồng thời trong lúc constructor snapshot; nếu có, cần một read boundary nhất quán.
- `amountCents`/`totalCents` báo lỗi khi tràn `long`; nghiệp vụ tiền tệ phức tạp cần chính sách riêng cho thuế, làm tròn, tỷ giá.
- Bản mới và bản cũ cùng có version 7 là **hai proposal từ snapshot v7**; không được ghi đè cả hai mà bỏ qua version check.

## 30. Kết quả trước–sau và những gì được giữ nguyên

Từ `main` của chương trình:

| Thuộc tính | `original` | `finalOrder` |
| --- | --- | --- |
| `id` | O-1 | O-1 |
| `version` | 7 | 7 (proposal, chưa commit) |
| `customer.id` | C-1 | C-1 |
| `customer.email` | an@example.test | an@example.test |
| `address.street` | 12 Phố A | 12 Phố A |
| `address.city` | Hà Nội | Đà Nẵng |
| `address.postalCode` | 100000 | 100000 |
| `BOOK.quantity` | 2 | 3 |
| `PEN.quantity` | 1 | 1 |
| `totalCents` | 40000 | 55000 |
| `notes.source` | web | web |
| `notes.priority` | không có | express |

Thay đổi `mutableLines.clear()` sau khi tạo Order **không xóa** Lines trong Order. Thay đổi `mutableNotes.put("source","mobile")` **không sửa** notes trong Order.

### Hai đường copy hoạt động độc lập

`changeCustomerCity` tạo lại `Address → Customer → Order`; không cần sao chép lại từng `OrderLine`.

`changeQuantity` tạo lại `OrderLine BOOK → List → Order`; không cần tạo lại `Customer` hoặc `Address`.

`withNote` tạo lại `Map → Order`; không cần sao chép lại List hoặc Customer.

Đó là lợi thế cốt lõi của **giá trị bất biến và chia sẻ cấu trúc hợp lệ**: những nhánh không đổi được giữ theo giá trị, còn nhánh thay đổi được tạo mới.

## 31. Kiểm thử JUnit 5: bản cũ không đổi, bản mới đúng

JUnit 5 là thư viện bên ngoài Java SE. Các ví dụ test sau giả định file `NestedImmutableUpdateLabTest.java` nằm cùng package với `NestedImmutableUpdateLab`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class NestedImmutableUpdateLabTest {

    private NestedImmutableUpdateLab.Order sample() {
        var address = new NestedImmutableUpdateLab.Address(
            "12 Phố A", "Hà Nội", "100000"
        );

        var customer = new NestedImmutableUpdateLab.Customer(
            "C-1", "an@example.test", address
        );

        return new NestedImmutableUpdateLab.Order(
            "O-1",
            7L,
            customer,
            List.of(
                new NestedImmutableUpdateLab.OrderLine(
                    "BOOK", 2, 15_000L
                ),
                new NestedImmutableUpdateLab.OrderLine(
                    "PEN", 1, 10_000L
                )
            ),
            Map.of("source", "web")
        );
    }

    @Test
    void changingCityPreservesOtherFieldsAndOldOrder() {
        var before = sample();
        var after = before.changeCustomerCity("Đà Nẵng");

        assertEquals(
            "Hà Nội", before.customer().address().city()
        );
        assertEquals(
            "Đà Nẵng", after.customer().address().city()
        );

        assertEquals(before.id(), after.id());
        assertEquals(before.version(), after.version());
        assertEquals(
            before.customer().email(),
            after.customer().email()
        );
        assertEquals(
            before.customer().address().street(),
            after.customer().address().street()
        );
        assertEquals(
            before.customer().address().postalCode(),
            after.customer().address().postalCode()
        );
        assertEquals(before.lines(), after.lines());
        assertEquals(before.notes(), after.notes());
    }

    @Test
    void changingQuantityKeepsOriginalLinesAndCustomer() {
        var before = sample();
        var after = before.changeQuantity("BOOK", 3);

        assertEquals(40_000L, before.totalCents());
        assertEquals(55_000L, after.totalCents());

        assertEquals(2, before.lines().get(0).quantity());
        assertEquals(3, after.lines().get(0).quantity());
        assertEquals(before.lines().get(1), after.lines().get(1));
        assertEquals(before.customer(), after.customer());
        assertEquals(before.notes(), after.notes());
    }

    @Test
    void constructorDoesNotKeepMutableListOrMap() {
        var address = new NestedImmutableUpdateLab.Address(
            "Street", "City", "Code"
        );
        var customer = new NestedImmutableUpdateLab.Customer(
            "C", "c@example.test", address
        );

        var lines = new ArrayList<
            NestedImmutableUpdateLab.OrderLine
        >();
        lines.add(
            new NestedImmutableUpdateLab.OrderLine(
                "SKU", 1, 50L
            )
        );

        var notes = new HashMap<String, String>();
        notes.put("source", "web");

        var order = new NestedImmutableUpdateLab.Order(
            "O", 0L, customer, lines, notes
        );

        lines.clear();
        notes.put("source", "mobile");

        assertEquals(1, order.lines().size());
        assertEquals("web", order.notes().get("source"));

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.lines().clear()
        );
        assertThrows(
            UnsupportedOperationException.class,
            () -> order.notes().put("x", "y")
        );
    }

    @Test
    void unknownSkuAndDuplicateSkuAreRejected() {
        var before = sample();

        assertThrows(
            IllegalArgumentException.class,
            () -> before.changeQuantity("MISSING", 3)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> before.addLine(
                new NestedImmutableUpdateLab.OrderLine(
                    "BOOK", 1, 10L
                )
            )
        );
    }

    @Test
    void withNoteDoesNotChangePreviousNotes() {
        var before = sample();
        var after = before.withNote("priority", "express");

        assertFalse(before.notes().containsKey("priority"));
        assertEquals(
            "express", after.notes().get("priority")
        );
        assertEquals("web", after.notes().get("source"));
    }

    @Test
    void monetaryOverflowIsNotSilentlyAccepted() {
        var before = sample();

        var huge = new NestedImmutableUpdateLab.OrderLine(
            "HUGE", 2, Long.MAX_VALUE
        );

        var after = before.addLine(huge);

        assertThrows(
            ArithmeticException.class,
            after::totalCents
        );
    }
}
```

Những test này kiểm tra **một phần hợp đồng**. Chúng chưa chạy thử transaction thật, thread concurrency hoặc mọi combination của schema.

## 32. Property-based testing cho phép cập nhật

Khi có nhiều cấp lồng nhau, chỉ kiểm tra giá trị mới **chưa đủ**. Cần test những phần **không được thay đổi**.

### Luật “old remains old”

Với `update(x,a)=y`:

\[
observe(x)_{\text{sau update}}=observe(x)_{\text{trước update}}.
\]

Ví dụ cập nhật city không được đổi `customer.id`, `email`, `street`, `postalCode`, `lines`, `notes`, `version`.

### Luật “put–get” cho field cụ thể

\[
getCity(changeCity(order,c))=c
\]

với `c` là một giá trị city hợp lệ (hoặc dạng normalized nếu có quy tắc chuẩn hóa).

### Luật “put–put”

\[
changeCity(changeCity(order,a),b)
\equiv changeCity(order,b).
\]

Bởi vì lần cập nhật cuối thay cùng một field, và không có quy tắc phụ thuộc khác. Cần so sánh bằng `equals` theo giá trị.

### Luật cập nhật độc lập trên hai nhánh

Với `changeCity` và `withNote`, trong mô hình hiện tại hai phép có thể giao hoán **theo giá trị**:

```java
var left = sample()
    .changeCustomerCity("Huế")
    .withNote("priority", "express");

var right = sample()
    .withNote("priority", "express")
    .changeCustomerCity("Huế");

assertEquals(left, right);
```

Nhưng nếu ghi chú `"shippingFee"` phụ thuộc city và phải được tính lại khi đổi địa chỉ, hai phép sẽ **không nhất thiết độc lập**. Property chỉ hợp lệ khi domain invariant thật sự cho phép.

### Sinh dữ liệu kiểm thử

Một công cụ property-based như jqwik có thể sinh:

- Địa chỉ hợp lệ và giá trị city mới.
- List có SKU duy nhất.
- Quantity dương, giá không âm trong miền không tràn.
- Map key/value không null.
- Các trường hợp null/khóa không tồn tại để test lỗi.

Tách **miền hợp lệ** để test luật khỏi **miền không hợp lệ** để test validation; không coi exception dự kiến là lỗi luật.

## 33. Refactor từng bước từ setter chain sang immutable updates

Giả sử code cũ:

```java
order.getCustomer()
    .getAddress()
    .setCity(newCity);

order.getLines()
    .get(index)
    .setQuantity(newQuantity);
```

Những thao tác này sửa các object đang sống, có thể là ORM/SDK bean hoặc shared state.

### Bước 1 — Tìm owner và alias

Xác định ai đang giữ `order`/`customer`/`address`/`lines`. Có thread hoặc request khác đang đọc/cập nhật cùng object không? Getter có lazy I/O không?

### Bước 2 — Xác định value snapshot

Tạo domain records với các field cần tính; snapshot các collection và object mutable ở boundary. Không đưa cả ORM entity sống vào pure core.

### Bước 3 — Đặt invariant ở constructor/factory

Ví dụ quantity dương, SKU duy nhất, address bắt buộc. Nếu rule dựa trên nhiều field, constructor/factory phải đảm bảo trạng thái mới hợp lệ.

### Bước 4 — Chuyển setter thành domain operations

```java
Order changed = oldOrder
    .changeCustomerCity(newCity)
    .changeQuantity(targetSku, newQuantity);
```

Không biến API thành `setNestedFieldByPath("customer.address.city",...)` khi nghiệp vụ cần validation và phân quyền.

### Bước 5 — Tách ghi dữ liệu ra khỏi giá trị

Một pure operation trả `changed`; tầng repository thực hiện conditional save với expected version. Nếu conflict, xử lý ở shell theo policy.

### Bước 6 — Test “không thay đổi ngoài ý định”

Ngoài field mới, test cả những field phải bảo toàn. Test alias nguồn, null, duplicate, not-found và exception.

### Bước 7 — Đo hiệu năng

Nếu số phiên bản và kích thước collection lớn, đo CPU, allocation/GC, latency và xem xét persistent structure/chunking/batch update. **Không hy sinh bất biến miền chỉ vì một benchmark chưa đại diện thực tế**.

## 34. Checklist khi review một cập nhật lồng nhau

- [ ] Dữ liệu nguồn đã thực sự bất biến ở các node được chia sẻ chưa?
- [ ] Có bean, List, Map, array hoặc Date mutable đang bị giữ alias không?
- [ ] Đường đi cập nhật đã tạo lại đầy đủ các tổ tiên cần thiết chưa?
- [ ] Các nhánh không đổi có được bảo toàn giá trị không?
- [ ] Có field cùng kiểu dễ bị lấy nhầm (billing/shipping, old/new) không?
- [ ] Có một API `withX` hoặc domain operation tập trung trách nhiệm copy không?
- [ ] Constructor/factory có validate và snapshot đầu vào không?
- [ ] Có rule giữa nhiều field phải được tính lại khi một field đổi không?
- [ ] Thao tác với ID/key không tồn tại có hợp đồng lỗi rõ ràng không?
- [ ] Trùng ID/SKU có bị từ chối hay được cho phép theo domain không?
- [ ] Input null, collection rỗng, key thiếu được phân biệt rõ không?
- [ ] Có phân biệt “không gửi field” và “muốn xóa field” trong API PATCH không?
- [ ] Callback update có thể được gọi lại (AtomicReference, retry) không?
- [ ] Callback cập nhật có side effect cần exactly-once không?
- [ ] Ghi DB có expected version/transaction phù hợp không?
- [ ] Không dùng object identity làm điều kiện quyết định giá trị đổi?
- [ ] Kiểm thử cả kết quả mới và dữ liệu cũ không thay đổi?
- [ ] Nếu copy List/Map lớn nhiều lần, đã đo chi phí chưa?
- [ ] Nếu dùng persistent collection, các phần tử có immutable không?
- [ ] Có audit/security/authorization bên ngoài pure update không?

## 35. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Chỉ cần `new Order` là đã deep copy” | Order mới có thể chia sẻ các object con mutable |
| “Record tự sao chép mọi component” | Record giữ reference, không deep-copy |
| “`List.copyOf` sao chép cả bean phần tử” | Chỉ snapshot cấu trúc, không clone phần tử |
| “Tạo Address mới là đủ đổi city của Order” | Cần tạo lại Customer và Order trên đường đi |
| “Copy toàn bộ graph luôn là an toàn nhất” | Vòng tham chiếu, resource, identity và chi phí có thể rất phức tạp |
| “Path copy trên ArrayList chỉ mất `O(depth)`” | Copy cả cấu trúc List ở cấp thay có thể `O(n)` |
| “Persistent collection luôn nhanh hơn List” | Phụ thuộc workload và implementation |
| “Persistent list tự biến bean thành immutable” | Object con mutable vẫn có thể bị sửa qua alias |
| “`withX` không cần bảo trì khi schema đổi” | Method copy vẫn phải giữ đầy đủ các field mới |
| “Compiler bắt mọi lỗi copy nhầm” | Field cùng kiểu có thể bị truyền nhầm mà vẫn biên dịch |
| “Chỉ sửa city sẽ không ảnh hưởng invariant nào khác” | Phí vận chuyển/tax có thể phụ thuộc city |
| “Lưu total cũ khi đổi quantity là hợp lệ” | Derived state có thể stale và không nhất quán |
| “Snapshot immutable tức là luôn mới nhất” | DB có thể đổi sau khi chụp |
| “Hai request cập nhật immutable object không bị lost update” | Ghi đè không điều kiện vẫn làm mất cập nhật |
| “AtomicReference updater được gọi đúng một lần” | CAS retry có thể gọi lại function |
| “Lens tự giải quyết transaction” | Lens chỉ mô tả get/set trên giá trị |
| “Optional rỗng luôn nghĩa là không thay đổi” | PATCH cần phân biệt Keep/Clear/Set |
| “Gọi `==` là test bất biến” | Identity khác equality theo giá trị |
| “Thay immutable field là thao tác cập nhật DB” | Ghi hạ tầng là side effect riêng |
| “Không được dùng ArrayList trong pure core” | Mutable builder cục bộ không rò có thể phù hợp |
| “Một test giá trị cuối đủ chứng minh không có lỗi” | Cần test cả nhánh không đổi và old snapshot |
| “Giữ version khi copy nghĩa là đã commit” | Version của proposal phải được nơi lưu trữ kiểm tra và cập nhật |

## 36. Bài tập thực hành

### Bài 1 — Nhận diện path copy

Một `Order` chứa `Customer`, chứa `Address`. Muốn đổi `Address.city` mà không sửa Order cũ, những nút nào cần tạo lại?

### Bài 2 — Kiểm tra alias

`record Bag(List<StringBuilder> items) {}` và constructor dùng `List.copyOf`. Caller sửa `StringBuilder` gốc. Bag có thay đổi quan sát được không?

### Bài 3 — Lỗi truyền nhầm field

Trong `Address(street,city,postalCode)`, việc gọi `new Address(old.postalCode(), city, old.street())` có biên dịch không? Làm sao giảm nguy cơ này?

### Bài 4 — List theo index

Hãy viết một cập nhật `List<OrderLine>` tại index 2 mà không sửa list gốc. Những trường hợp lỗi nào cần cân nhắc?

### Bài 5 — List theo SKU

Nếu `changeQuantity` tìm thấy hai line cùng SKU, nên chọn một dòng đầu tiên hay báo lỗi? Điều gì quyết định câu trả lời?

### Bài 6 — Map nested

Với `Map<String,List<LineValue>>`, muốn đổi một Line trong kho `HN` thì phải cập nhật những lớp nào?

### Bài 7 — Không có khóa

Với phương thức `withNote(key,value)`, nếu key chưa có, nên thêm hay báo lỗi? Cần diễn đạt hợp đồng như thế nào?

### Bài 8 — Địa chỉ phụ thiếu

Nếu `secondaryAddress=Optional.empty`, `changeSecondaryCity` nên làm gì? Nêu ít nhất hai chính sách hợp lý.

### Bài 9 — Field patch

Vì sao dùng `String city=null` không đủ để phân biệt “không gửi city” và “gửi city=null để xóa”?

### Bài 10 — Derived total

Một Order giữ cả List lines và totalCents. Đổi quantity mà quên tính lại total có tạo bất nhất không?

### Bài 11 — Giao hoán

`changeCity` và `changeQuantity` có thể giao hoán trong mọi mô hình không? Cho ví dụ không giao hoán.

### Bài 12 — Chia sẻ cấu trúc

Khi chỉ đổi city, Order mới có thể dùng chung List<OrderLine> cũ không? Cần điều kiện gì?

### Bài 13 — Copy-on-write List lớn

Một ứng dụng copy 100.000 phần tử List sau mỗi lần thay một phần tử, vài nghìn lần mỗi giây. Cần đo gì và xem xét cấu trúc nào?

### Bài 14 — AtomicReference

Vì sao không đặt `sendEmail()` trong function truyền vào `updateAndGet`?

### Bài 15 — Version

Hai request cùng đọc version 7, mỗi request tạo một Order mới. Tại sao cần conditional write ở DB?

### Bài 16 — Lens law

Nêu ý nghĩa của `get(set(s,a))=a`. Điều gì cần thay đổi nếu giá trị được normalize khi set?

### Bài 17 — Structural sharing

Một persistent vector có thể dùng chung một node chứa bean mutable không? Điều gì xảy ra nếu bean bị sửa?

### Bài 18 — Kiểm thử bảo toàn field

Hãy viết các assert cho `changeCustomerCity`: không chỉ city mới, mà cả street, postal code, email, lines, notes và version không đổi.

### Bài 19 — Chọn API

Với một model chỉ có hai cấp lồng nhau và một phép cập nhật duy nhất, có nhất thiết phải đưa thư viện lens vào không?

### Bài 20 — Ranh giới I/O

Ứng dụng nhận JSON PATCH, đọc Order từ DB, đổi city và gửi sự kiện. Đâu là pure core, đâu là effectful shell? Làm sao xử lý conflict?

## 37. Hướng dẫn giải bài tập

**Bài 1.** Tạo `Address` mới, `Customer` mới trỏ tới Address mới, rồi `Order` mới trỏ tới Customer mới. Các nhánh không đổi có thể chia sẻ nếu immutable.

**Bài 2.** Có. `List.copyOf` giữ cùng tham chiếu `StringBuilder`. Khi Builder bị sửa, giá trị quan sát qua Bag đổi. Cần chuyển phần tử thành String/value immutable.

**Bài 3.** Có, vì ba field đều là String đúng kiểu. Dùng `withCity`, value object cho các khái niệm khác nhau và test bảo toàn field.

**Bài 4.** Tạo `ArrayList<>(source)`, lấy line cũ, thay bằng line mới qua `set` trong bản copy, trả `List.copyOf(copy)`. Xử lý index âm/vượt biên, null, quantity không hợp lệ và phần tử mutable nếu có.

**Bài 5.** Theo domain. Nếu SKU là khóa duy nhất, constructor phải từ chối trùng và cập nhật chỉ một line. Nếu trùng SKU có ý nghĩa (lô hàng/option), cần khóa chính xác hơn; không sửa tùy tiện dòng đầu.

**Bài 6.** Tạo `LineValue` mới, List của `HN` mới, Map mới. List kho khác có thể dùng chung nếu bất biến.

**Bài 7.** `withNote` thường có nghĩa thêm hoặc thay. Nếu cần “chỉ thay key đã tồn tại”, dùng tên như `replaceExistingNote` và báo lỗi khi thiếu. Contract phải tường minh.

**Bài 8.** Có thể báo MissingAddress, hoặc yêu cầu cung cấp đầy đủ thông tin để tạo Address mới. Không tự tạo dữ liệu rỗng phá invariant.

**Bài 9.** Phải giữ thông tin field có được gửi không, hoặc một ADT có ba nhánh `Keep/SetTo/Clear`. `Optional.empty` đơn lẻ không đủ khi empty mang nhiều nghĩa.

**Bài 10.** Có. Tổng cũ không phản ánh lines mới. Có thể không lưu total dẫn xuất, hoặc tính lại có validation theo một điểm duy nhất.

**Bài 11.** Không trong mọi miền. Nếu phí shipping được xác định từ city và quantity/khối lượng, đổi city có thể làm thay phí, và thứ tự update với recomputation có ảnh hưởng.

**Bài 12.** Có nếu List và toàn bộ phần tử liên quan là immutable theo hợp đồng. Không an toàn nếu List giữ bean mutable có alias ngoài.

**Bài 13.** Đo CPU, allocations/op, GC, latency, peak memory; cân nhắc persistent vector/map, indexing hoặc batch update với builder local. Không giả định một thuật toán nhanh nhất trên mọi workload.

**Bài 14.** `updateAndGet` có thể gọi lại updater nếu CAS thất bại. Email có thể gửi nhiều lần dù chỉ một thay state thành công. Đưa effect ra ngoài và thiết kế idempotency nếu cần.

**Bài 15.** B cập nhật từ version cũ có thể ghi đè thay đổi A. DB cần atomic expected-version check, báo Conflict hoặc đọc lại rồi tính lại theo chính sách.

**Bài 16.** Sau khi đặt phần giá trị `a`, đọc lại phải được `a`. Nếu setter canonicalize giá trị, luật cần so với dạng canonical hoặc chỉ định miền giá trị đã chuẩn hóa.

**Bài 17.** Không an toàn theo nghĩa deep immutability nếu bean có thể sửa qua alias. Cả hai phiên bản có thể nhìn thấy mutation dù node cấu trúc được chia sẻ bất biến.

**Bài 18.** Bên cạnh `assertEquals(newCity, after.customer().address().city())`, so tất cả field khác với phiên bản trước; đồng thời xác nhận city trong bản cũ vẫn như trước.

**Bài 19.** Không. `withCity`/`withAddress` hoặc domain operation thường đủ, dễ hiểu hơn. Lens phù hợp khi có nhiều đường cập nhật lồng nhau và cần hợp thành abstraction thường xuyên.

**Bài 20.** Shell parse/validate request, load snapshot và version, rồi truyền vào pure domain operation `changeCustomerCity`. Shell gọi conditional write và phát event theo transaction/outbox policy phù hợp; conflict báo cho caller hoặc reload+tính lại nếu an toàn.

## 38. Tổng kết

**Cập nhật dữ liệu lồng nhau bất biến** là một phép biến đổi **cấu trúc giá trị cũ thành cấu trúc giá trị mới**, không phải sửa lá bên trong object graph rồi hy vọng mọi nơi khác không nhìn thấy. Để thay một field nằm sâu, ta thường cần tạo lại **những nút tổ tiên trên đường đi**; các nhánh không đổi có thể được **chia sẻ** khi chúng thực sự immutable theo hợp đồng.

**Sao chép thủ công có giới hạn rõ ràng:** constructor lồng nhau dài, dễ truyền nhầm field cùng kiểu, bỏ sót field khi schema đổi, quên tính lại giá trị dẫn xuất, quên validation, giữ alias mutable và dễ làm rối trách nhiệm khi cập nhật List/Map sâu. `record`, `final`, `List.copyOf` và `Map.copyOf` chỉ giải quyết một phần; muốn bất biến sâu phải kiểm soát **toàn bộ graph được quan sát**.

Các công cụ thay thế cần chọn theo độ phức tạp thật: `withX` và thao tác domain cho model nhỏ; lens khi cần hợp thành nhiều đường cập nhật; local builder khi dựng kết quả lớn; persistent structures khi cập nhật thường xuyên và cần giữ nhiều version. **Path copying bằng ArrayList/HashMap vẫn có chi phí copy collection**, không tương đương tự động với cập nhật logarit của một cấu trúc persistent.

Cuối cùng, một bản Order bất biến **không tự giải quyết race hay lost update ở DB**. Tầng lưu trữ vẫn phải chịu trách nhiệm về version, transaction, retry, idempotency và tác dụng phụ. Đây là tinh thần thực dụng của lập trình hàm trong Java: **tính toán và cập nhật giá trị thuần ở lõi; trạng thái và I/O được quản lý rõ ở ranh giới**.

**Câu hỏi kết thúc khi review một phép cập nhật:** “Đường nào được tạo lại, nhánh nào được chia sẻ, ai còn quyền sửa, invariant nào phải giữ, và điều gì xảy ra nếu một writer khác ghi trước?” Nếu trả lời được đủ năm điều đó, thiết kế cập nhật lồng nhau đã có nền tảng đáng tin cậy.


