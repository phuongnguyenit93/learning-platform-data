# Phân biệt sửa đối tượng phần tử với thay phần tử trong collection

Vòng lặp **for-each** (hay *enhanced for*) được giới thiệu từ Java 5 và vẫn là cách duyệt mảng, collection rất phổ biến. Một điểm dễ nhầm là khi biến vòng lặp tham chiếu đến một đối tượng, ta có thể **sửa trạng thái của đối tượng đó**, nhưng **gán đối tượng khác cho biến vòng lặp không thay thế phần tử trong collection**.

Hai thao tác nhìn khá giống nhau:

```java
for (Product product : products) {
    product.setPrice(100);                  // Sửa đối tượng đang được tham chiếu.
}

for (Product product : products) {
    product = new Product("NEW", 100);      // Chỉ gán lại biến cục bộ product.
}
```

Trong đoạn minh họa, giả sử `Product` là lớp có phương thức `setPrice` và constructor tương ứng. Vòng đầu thay đổi trạng thái các `Product` mà danh sách đang giữ; vòng sau **không thay thế** các phần tử trong `products`. Bài này giải thích lý do, cách thực hiện đúng từng nhu cầu và những lưu ý khi collection có thể hoặc không thể thay đổi.

## 1. For-each hoạt động với phần tử như thế nào?

Cú pháp chung của for-each:

```java
for (ElementType element : source) {
    // Xử lý element.
}
```

`source` phải là mảng hoặc một đối tượng triển khai `Iterable` phù hợp. Đối với collection triển khai `Iterable`, Java sử dụng cơ chế `Iterator` để duyệt lần lượt các phần tử. Có thể hình dung một vòng:

```java
for (String value : names) {
    System.out.println(value);
}
```

tương đương về ý tưởng với:

```java
import java.util.Iterator;

for (Iterator<String> it = names.iterator(); it.hasNext(); ) {
    String value = it.next();
    System.out.println(value);
}
```

Đây là minh họa cơ chế duyệt collection, không phải bản dịch máy móc áp dụng cho mọi biểu thức: for-each trên **mảng** dùng vị trí phần tử, còn một biểu thức nguồn có thể được đánh giá theo quy tắc riêng của ngôn ngữ. Điểm cần nhớ là **biến `value` chỉ là biến cục bộ nhận giá trị của phần tử ở mỗi lượt**, không phải một “ô” cho phép thay thế vị trí trong nguồn bằng phép gán.

Với kiểu nguyên thủy như `int`, biến vòng lặp nhận bản sao giá trị. Với kiểu tham chiếu như `Product`, biến vòng lặp nhận **bản sao của tham chiếu** tới đối tượng, không phải bản sao độc lập của đối tượng.

## 2. Sửa trạng thái đối tượng phần tử: thay đổi được quan sát qua collection

Xét một lớp có trạng thái có thể thay đổi (*mutable object*):

```java
public class Product {
    private final String code;
    private int price;

    public Product(String code, int price) {
        this.code = code;
        this.price = price;
    }

    public String getCode() {
        return code;
    }

    public int getPrice() {
        return price;
    }

    public void setPrice(int price) {
        this.price = price;
    }
}
```

Khi danh sách lưu `Product`, các phần tử trong danh sách là **tham chiếu đến đối tượng**:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));
products.add(new Product("B", 200));

for (Product product : products) {
    product.setPrice(product.getPrice() + 10);
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(products.get(1).getPrice()); // 210
```

Trong từng lượt:

1. Danh sách giữ tham chiếu đến một đối tượng `Product`.
2. Biến cục bộ `product` nhận một bản sao của tham chiếu ấy.
3. Lời gọi `product.setPrice(...)` **thay đổi trường `price` của chính đối tượng**.
4. Vì danh sách vẫn tham chiếu đến cùng đối tượng nên đọc lại qua `products.get(i)` thấy giá trị mới.

Sơ đồ ý tưởng:

```text
products[0] ───────┐
                   ▼
              Product A (price = 100)
                   ▲
product ───────────┘

Sau product.setPrice(110):
products[0] và product vẫn trỏ tới Product A (price = 110).
```

**Điều kiện:** đối tượng cần có trạng thái thay đổi được thông qua API phù hợp. `String`, `Integer` và các kiểu giá trị bất biến không có setter làm thay đổi nội dung của chính đối tượng đó. Việc sửa trạng thái đối tượng cũng có thể ảnh hưởng đến những tham chiếu khác đang giữ cùng đối tượng, không chỉ danh sách hiện tại.

### 2.1. Nhiều vị trí cùng tham chiếu một đối tượng

```java
Product shared = new Product("SHARED", 50);
List<Product> products = new ArrayList<Product>();
products.add(shared);
products.add(shared);

for (Product product : products) {
    product.setPrice(product.getPrice() + 10);
}

System.out.println(shared.getPrice());           // 70
System.out.println(products.get(0).getPrice());  // 70
System.out.println(products.get(1).getPrice());  // 70
```

Danh sách có **hai vị trí nhưng chỉ một đối tượng**. Mỗi lượt lại sửa cùng đối tượng, nên tăng giá hai lần. Khi thiết kế thao tác cập nhật, cần hiểu collection chứa những tham chiếu độc lập hay nhiều tham chiếu trỏ tới cùng một đối tượng.

## 3. Gán lại biến for-each: không thay thế phần tử trong collection

Hãy so sánh với phép gán lại biến vòng lặp:

```java
List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));

Product original = products.get(0);

for (Product product : products) {
    product = new Product("REPLACED", 999);
    System.out.println(product.getCode()); // REPLACED
}

System.out.println(products.get(0).getCode()); // A
System.out.println(products.get(0) == original); // true
```

Lệnh `product = new Product(...)` chỉ thay đổi **tham chiếu đang nằm trong biến cục bộ `product`**. Nó không gọi `List.set`, không thay đổi vị trí trong `products` và không làm đối tượng ban đầu biến mất.

```text
Trước phép gán:
products[0] ──────► Product A
product ──────────► Product A

Sau product = new Product("REPLACED", 999):
products[0] ──────► Product A
product ──────────► Product REPLACED
```

Java luôn **truyền giá trị** (*pass-by-value*). Với đối tượng, giá trị được truyền hoặc gán là tham chiếu; việc gán một tham chiếu mới cho biến không cập nhật một biến/thành phần khác từng chứa cùng tham chiếu cũ.

**Không nên nhầm** phép gán lại `product` với lời gọi `product.setPrice(...)`: phép gán thay đổi biến tham chiếu, còn setter thay đổi đối tượng mà tham chiếu đang trỏ tới.

## 4. Muốn thay phần tử trong `List`: dùng `set(index, value)`

Nếu mục tiêu là đặt một đối tượng **khác** vào cùng vị trí, cần thao tác với vị trí của danh sách:

```java
import java.util.ArrayList;
import java.util.List;

List<Product> products = new ArrayList<Product>();
products.add(new Product("A", 100));
products.add(new Product("B", 200));

Product oldFirst = products.get(0);

for (int i = 0; i < products.size(); i++) {
    Product current = products.get(i);
    products.set(i, new Product(current.getCode(), current.getPrice() + 10));
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(oldFirst.getPrice());        // 100
System.out.println(products.get(0) == oldFirst); // false
```

`List.set(index, newElement)` **thay tham chiếu ở vị trí chỉ định** và trả về phần tử cũ. Nó không tự thay đổi trạng thái đối tượng cũ: nếu một biến khác còn giữ tham chiếu `oldFirst`, biến ấy vẫn trỏ tới đối tượng cũ có giá 100.

`set` là một thao tác thay phần tử mà không làm thay đổi kích thước danh sách. Tuy nhiên, `List.set` là thao tác **tùy chọn** theo hợp đồng `List`; các cách triển khai danh sách không hỗ trợ thay đổi sẽ ném `UnsupportedOperationException`.

Với `ArrayList`, duyệt theo chỉ số là phù hợp. Với một số danh sách như `LinkedList`, truy cập lặp lại bằng `get(i)` có thể tốn chi phí đáng kể; khi đó nên cân nhắc `ListIterator` để duyệt và thay thế.

## 5. Thay phần tử ngay khi duyệt bằng `ListIterator.set`

For-each giúp viết gọn việc đọc từng phần tử nhưng **không cho truy cập trực tiếp vị trí hiện tại để thay**. Nếu cần một vòng duyệt có khả năng thay phần tử tại vị trí vừa duyệt, `ListIterator<T>` là công cụ thích hợp:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<Product> products = new ArrayList<Product>(
        Arrays.asList(
                new Product("A", 100),
                new Product("B", 200)));

ListIterator<Product> it = products.listIterator();
while (it.hasNext()) {
    Product current = it.next();
    Product replacement =
            new Product(current.getCode(), current.getPrice() + 10);
    it.set(replacement);
}

System.out.println(products.get(0).getPrice()); // 110
System.out.println(products.get(1).getPrice()); // 210
```

`it.next()` trả về phần tử tiếp theo và xác định phần tử vừa được duyệt; `it.set(replacement)` **thay phần tử vừa trả về** bằng đối tượng mới. Đọc từ danh sách sau vòng lặp sẽ thấy các tham chiếu mới.

Cần lưu ý:

- `Iterator<T>` thông thường **không có** phương thức `set`; `ListIterator<T>` mới cung cấp khả năng thay phần tử.
- `ListIterator.set` chỉ hợp lệ theo trạng thái iterator phù hợp, sau `next()` hoặc `previous()` và khi chưa có thao tác `remove`/`add` làm mất điều kiện gọi `set`. Gọi sai trình tự có thể ném `IllegalStateException`.
- Không phải danh sách nào cũng hỗ trợ `set`. Một danh sách không sửa được có thể ném `UnsupportedOperationException`.
- `set` trên iterator và `set` trên danh sách là **thay thế vị trí**; chúng khác với setter của đối tượng như `product.setPrice(...)`.

Nếu thao tác chỉ nhằm sửa trạng thái đối tượng hiện hữu, for-each thường ngắn và dễ hiểu hơn. Chọn `ListIterator.set` khi yêu cầu nghiệp vụ thực sự là **thay đối tượng** trong `List`.

## 6. Phân biệt thay phần tử với thay đổi cấu trúc collection

Cần tách ba loại thao tác:

| Thao tác | Điều gì thay đổi? | Ví dụ |
| --- | --- | --- |
| **Sửa đối tượng** | Trạng thái bên trong đối tượng, tham chiếu trong danh sách giữ nguyên | `product.setPrice(200)` |
| **Thay phần tử** | Tham chiếu tại một vị trí của `List`, kích thước thường giữ nguyên | `products.set(i, other)`, `it.set(other)` |
| **Thay đổi cấu trúc** | Thêm/bớt phần tử hoặc thay đổi cấu trúc theo quy tắc của collection | `products.add(other)`, `products.remove(i)` |

Với `ArrayList`, những thay đổi cấu trúc trực tiếp trong lúc một `Iterator`/for-each đang duyệt có thể làm iterator phát hiện sửa đổi và ném `ConcurrentModificationException`:

```java
for (Product product : products) {
    // Cách viết nguy hiểm khi dùng ArrayList:
    // if (product.getPrice() == 0) {
    //     products.remove(product);
    // }
}
```

Ngoại lệ này có thể xảy ra **ngay trong một luồng**, không đòi hỏi hai luồng chạy đồng thời. Cơ chế phát hiện *fail-fast* của nhiều iterator là nỗ lực phát hiện lỗi, **không phải bảo đảm chắc chắn ngoại lệ sẽ luôn được ném** và cũng không phải cơ chế đồng bộ an toàn luồng.

Muốn xóa phần tử khi duyệt một danh sách có hỗ trợ xóa, dùng chính iterator:

```java
import java.util.Iterator;

Iterator<Product> it = products.iterator();
while (it.hasNext()) {
    Product product = it.next();
    if (product.getPrice() == 0) {
        it.remove(); // Xóa phần tử vừa được trả về bởi next().
    }
}
```

`Iterator.remove` là thao tác tùy chọn: một số iterator không hỗ trợ và có thể ném `UnsupportedOperationException`. Nếu muốn **thêm** phần tử trong khi đang duyệt `List`, hãy xem xét `ListIterator.add`, với các quy tắc trạng thái và khả năng sửa đổi tương ứng.

**Điểm tinh tế:** `ArrayList.set(i, value)` thường không tính là thay đổi *cấu trúc* và thường không làm bộ kiểm tra `modCount` của iterator báo lỗi. Dẫu vậy, việc gọi `list.set(...)` ngay trong for-each dễ gây hiểu nhầm vì biến vòng lặp đã nhận phần tử trước phép thay; ưu tiên vòng lặp theo chỉ số hoặc `ListIterator.set` để ý định rõ ràng.

## 7. Với `String` và kiểu bất biến, muốn đổi giá trị phải thay phần tử

`String` là kiểu bất biến: phương thức `toUpperCase()` tạo kết quả chuỗi khác khi cần, **không sửa** đối tượng chuỗi cũ:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<String>(
        Arrays.asList("an", "binh"));

for (String name : names) {
    name = name.toUpperCase(); // Gán lại biến cục bộ; danh sách không đổi.
}

System.out.println(names); // [an, binh]
```

Muốn lưu kết quả biến đổi vào danh sách:

```java
for (int i = 0; i < names.size(); i++) {
    names.set(i, names.get(i).toUpperCase());
}

System.out.println(names); // [AN, BINH]
```

Hoặc tạo **danh sách kết quả mới**, hữu ích khi không muốn sửa danh sách nguồn:

```java
List<String> upper = new ArrayList<String>();
for (String name : names) {
    upper.add(name.toUpperCase());
}
```

Trường hợp dữ liệu có thể là `null`, cần quy định rõ cách xử lý trước khi gọi `toUpperCase()`. Với các đối tượng bất biến như `String` hoặc `Integer`, phép biến đổi trả về giá trị mới; cách cập nhật collection là thay phần tử hoặc xây dựng collection mới.

## 8. Mảng cũng có phân biệt tương tự

For-each áp dụng cho cả mảng. Với mảng nguyên thủy, biến lặp là bản sao giá trị:

```java
int[] numbers = {1, 2, 3};

for (int number : numbers) {
    number = number * 10;
}

System.out.println(numbers[0]); // 1, không đổi.

for (int i = 0; i < numbers.length; i++) {
    numbers[i] = numbers[i] * 10;
}

System.out.println(numbers[0]); // 10
```

Với mảng đối tượng, ta có thể sửa nội dung của đối tượng nhưng không thể thay ô mảng bằng cách gán biến for-each:

```java
Product[] products = {new Product("A", 100)};

for (Product product : products) {
    product.setPrice(150);        // Sửa trạng thái đối tượng.
    product = new Product("B", 200); // Không thay products[0].
}

System.out.println(products[0].getCode());  // A
System.out.println(products[0].getPrice()); // 150

products[0] = new Product("B", 200); // Thay ô mảng thật sự.
```

Điều này củng cố quy tắc: for-each **không tạo ra một biến đại diện có thể gán trực tiếp vào ô của nguồn**, dù nguồn là mảng hay collection.

## 9. Collection không cho sửa không có nghĩa phần tử bất biến

Có hai câu hỏi độc lập:

1. **Có được thêm, xóa hoặc thay phần tử trong collection không?**
2. **Bản thân đối tượng phần tử có thể thay đổi trạng thái không?**

Một danh sách không cho sửa (*unmodifiable list*) có thể vẫn giữ các tham chiếu tới đối tượng mutable. Ví dụ:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<Product> mutableList = new ArrayList<Product>();
mutableList.add(new Product("A", 100));
List<Product> view = Collections.unmodifiableList(mutableList);

// Không được thay phần tử qua view:
// view.set(0, new Product("B", 200)); // Ném UnsupportedOperationException.

for (Product product : view) {
    product.setPrice(150); // Hợp lệ: đối tượng Product vẫn mutable.
}

System.out.println(view.get(0).getPrice()); // 150
```

`Collections.unmodifiableList` có từ lâu và vẫn được dùng trong Java hiện đại. Nó cung cấp **view không cho sửa danh sách qua tham chiếu đó**, nhưng không tự sao chép hoặc đóng băng trạng thái của đối tượng bên trong. Nếu `mutableList` tiếp tục bị sửa ở nơi khác, `view` có thể phản ánh những thay đổi ấy.

Từ **Java 9**, `List.of(...)` cung cấp danh sách không cho sửa với cách tạo ngắn hơn; nhưng việc `List.of` không cho thay cấu trúc/phần tử cũng **không khiến các đối tượng mutable bên trong trở thành bất biến**. `List.of` không phải API của Java 5; các ví dụ chạy theo cú pháp Java 5 trong bài dùng `Collections.unmodifiableList`.

Để bảo vệ trạng thái dữ liệu thực sự, cần thiết kế phần tử bất biến, tạo bản sao phòng vệ hoặc kiểm soát quyền truy cập theo yêu cầu nghiệp vụ.

## 10. Lưu ý đặc biệt khi sửa phần tử của `Set` và khóa của `Map`

For-each có thể duyệt `Set<Product>`, và việc gọi setter trên đối tượng vẫn là sửa trạng thái đối tượng. Nhưng **cần đặc biệt thận trọng nếu trường bị sửa tham gia `equals()` hoặc `hashCode()`**:

```java
for (Product product : productSet) {
    // Chỉ nên làm nếu price không ảnh hưởng equals/hashCode của phần tử
    // hoặc cấu trúc dữ liệu được thiết kế để xử lý thay đổi đó.
    product.setPrice(product.getPrice() + 10);
}
```

Với các `Set` dựa trên hash như `HashSet`, thay đổi thông tin dùng tính `hashCode` khi phần tử đã được thêm vào có thể khiến `contains` hoặc `remove` không còn tìm được phần tử như mong đợi. Tương tự, sửa trạng thái của **khóa đã được đưa vào `HashMap`** có thể làm hỏng khả năng tra cứu nếu trường ấy tham gia `equals/hashCode`.

Với `TreeSet` và `TreeMap`, thay đổi trạng thái được dùng để so sánh/sắp xếp cũng có thể phá vỡ các bất biến của cấu trúc đã được xây dựng. Một cách thiết kế an toàn hơn là dùng thuộc tính định danh bất biến cho khóa/phần tử, hoặc chủ động xóa rồi thêm lại theo đúng API khi cần thay đổi định danh.

Đối với `Map`, nếu cần **thay giá trị gắn với một khóa**, ta nên gọi `map.put(key, newValue)` hoặc dùng `Map.Entry.setValue` khi view/implementation hỗ trợ, thay vì gán lại biến cục bộ khi duyệt `entrySet()`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<String, Integer>();
counts.put("A", Integer.valueOf(1));

for (Map.Entry<String, Integer> entry : counts.entrySet()) {
    entry.setValue(Integer.valueOf(entry.getValue().intValue() + 1));
}

System.out.println(counts.get("A")); // 2
```

`Map.Entry.setValue` là thao tác tùy chọn; một số dạng entry không hỗ trợ và có thể ném `UnsupportedOperationException`. Ví dụ sử dụng `HashMap` để minh họa một trường hợp được hỗ trợ.

## 11. Ví dụ Java 5 hoàn chỉnh: sửa trạng thái và thay phần tử

Chương trình `ForEachMutationDemo.java` dưới đây tự chứa và dùng các API Java 5 còn được sử dụng hiện nay. Kết quả in ra giúp quan sát hai thao tác khác nhau trên cùng một danh sách.

```java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.ListIterator;

public class ForEachMutationDemo {
    static final class Product {
        private final String code;
        private int price;

        Product(String code, int price) {
            this.code = code;
            this.price = price;
        }

        String getCode() {
            return code;
        }

        int getPrice() {
            return price;
        }

        void setPrice(int price) {
            this.price = price;
        }

        public String toString() {
            return code + ":" + price;
        }
    }

    public static void main(String[] args) {
        List<Product> products = new ArrayList<Product>();
        products.add(new Product("A", 100));
        products.add(new Product("B", 200));

        Product previousFirst = products.get(0);

        // 1. Sửa trạng thái của chính các đối tượng đang được lưu.
        for (Product product : products) {
            product.setPrice(product.getPrice() + 10);
        }
        System.out.println(products); // [A:110, B:210]
        System.out.println(previousFirst == products.get(0)); // true

        // 2. Chỉ gán lại biến cục bộ, không thay các phần tử.
        for (Product product : products) {
            product = new Product(product.getCode(), 0);
        }
        System.out.println(products); // [A:110, B:210]

        // 3. Thay các phần tử bằng đối tượng mới.
        ListIterator<Product> iterator = products.listIterator();
        while (iterator.hasNext()) {
            Product old = iterator.next();
            iterator.set(new Product(old.getCode(), old.getPrice() * 2));
        }
        System.out.println(products); // [A:220, B:420]
        System.out.println(previousFirst == products.get(0)); // false
        System.out.println(previousFirst.getPrice()); // 110

        // 4. Xóa an toàn qua Iterator, không sửa cấu trúc trực tiếp
        //    bằng products.remove(...) trong for-each.
        Iterator<Product> filter = products.iterator();
        while (filter.hasNext()) {
            if (filter.next().getPrice() > 300) {
                filter.remove();
            }
        }
        System.out.println(products); // [A:220]
    }
}
```

Lưu ý `previousFirst` vẫn tham chiếu tới đối tượng A **trước khi bị thay**. Sau bước 3, danh sách giữ một đối tượng A mới, còn `previousFirst` tiếp tục chỉ tới A cũ với giá 110. Đó là bằng chứng cụ thể rằng **thay phần tử** không đồng nghĩa với **sửa đối tượng cũ**.

## 12. Bảng chọn cách thực hiện theo mục tiêu

| Mục tiêu | Cách thực hiện phù hợp | Lưu ý |
| --- | --- | --- |
| Đọc hoặc xử lý từng phần tử | `for (T value : values)` | Cú pháp rõ, không cần quản lý iterator thủ công |
| Sửa trạng thái đối tượng mutable hiện có | `for (T value : values) value.update(...)` | Mọi tham chiếu cùng đối tượng đều quan sát được thay đổi |
| Thay một đối tượng trong `List` | `list.set(index, replacement)` | Cần vị trí và danh sách cho phép `set` |
| Thay lần lượt phần tử khi duyệt `List` | `ListIterator.set(replacement)` | Cần gọi `next`/`previous` hợp lệ trước khi `set` |
| Xóa phần tử trong lúc duyệt | `Iterator.remove()` | Iterator/danh sách phải hỗ trợ thao tác |
| Tạo dữ liệu mới nhưng không sửa nguồn | Duyệt và `add` vào collection kết quả mới | Quy định rõ có cần sao chép sâu đối tượng hay không |
| Chuyển đổi chuỗi/giá trị bất biến | `list.set(i, transform(list.get(i)))` hoặc tạo list mới | Gán lại biến for-each không làm thay đổi nguồn |
| Thay phần tử của mảng | `array[index] = replacement` | For-each không cho gán trực tiếp vào ô mảng |

## 13. Các lỗi thường gặp

**Lỗi 1 — Tưởng rằng `element = newValue` sửa danh sách.** Biến for-each chỉ là biến cục bộ. Muốn thay vị trí của `List`, dùng `List.set` hoặc `ListIterator.set`.

**Lỗi 2 — Tưởng rằng `element.setX(...)` tạo phần tử mới.** Setter thay đổi trạng thái đối tượng hiện tại; người giữ tham chiếu cũ cũng thấy kết quả.

**Lỗi 3 — Xóa trực tiếp khỏi `ArrayList` trong for-each.** Điều này có thể gây `ConcurrentModificationException` khi iterator tiếp tục duyệt. Dùng `Iterator.remove` hoặc một chiến lược lọc tạo collection mới.

**Lỗi 4 — Cho rằng `unmodifiableList` làm tất cả phần tử bất biến.** Nó chỉ chặn sửa danh sách qua view; đối tượng mutable trong danh sách vẫn có thể đổi trạng thái.

**Lỗi 5 — Sửa trường định danh của phần tử đang ở `HashSet` hoặc khóa của `HashMap`.** Nếu trường đó tham gia `equals/hashCode`, kết quả tra cứu có thể không còn đúng. Cân nhắc thiết kế định danh bất biến.

**Lỗi 6 — Tưởng mọi `List` đều hỗ trợ `set` hoặc `remove`.** Một số danh sách chỉ hỗ trợ đọc hoặc chỉ hỗ trợ các phép sửa nhất định. Cần dựa trên hợp đồng của implementation, không dựa vào cú pháp Java.

## 14. Bài tập thực hành

1. Cho `List<String> codes = new ArrayList<String>(Arrays.asList("a", "b"));`, hãy dự đoán kết quả sau vòng `for (String code : codes) { code = code.toUpperCase(); }`. Viết lại bằng `ListIterator.set` để danh sách trở thành `["A", "B"]`.
2. Tạo `List<Product>` gồm hai sản phẩm, dùng for-each tăng giá mỗi sản phẩm thêm 15. Sau đó thay từng `Product` bằng bản mới có cùng mã và giá tăng thêm 15. Giữ một tham chiếu tới đối tượng cũ để chứng minh sự khác biệt.
3. Thêm **cùng một** `Product` vào danh sách hai lần rồi tăng giá trong for-each. Giải thích vì sao giá thay đổi hai lần và đề xuất cách chỉ cập nhật mỗi đối tượng đúng một lần khi nghiệp vụ cần như vậy.
4. Viết đoạn mã xóa các sản phẩm giá bằng 0 bằng `Iterator.remove`; giải thích tại sao cách dùng `products.remove(product)` trong for-each không phải lựa chọn an toàn cho `ArrayList`.
5. Giải thích việc gọi setter lên phần tử của `Collections.unmodifiableList` khác gì gọi `list.set(index, value)`. Với `HashSet`, cần kiểm tra thêm điều gì trước khi thay đổi một trường của phần tử?

**Ghi nhớ:** for-each cung cấp một **biến cục bộ nhận giá trị phần tử ở mỗi lượt**. Nếu giá trị là tham chiếu, ta có thể sửa đối tượng mutable mà nó trỏ tới; **gán lại biến không thay phần tử trong nguồn**. Thay vị trí của `List` bằng `set` hoặc `ListIterator.set`, xóa khi duyệt bằng `Iterator.remove` khi được hỗ trợ, và tách bạch việc sửa đối tượng, thay phần tử, thay đổi cấu trúc cũng như tính bất biến của collection.
