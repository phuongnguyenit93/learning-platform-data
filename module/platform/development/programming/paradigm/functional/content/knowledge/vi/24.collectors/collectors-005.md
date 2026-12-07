# toMap: xử lý khóa trùng và lựa chọn cấu trúc lưu trữ

Trong **Stream API** của Java, `Collectors.toMap` biến một luồng phần tử thành cấu trúc ánh xạ **khóa → giá trị**. Phép biến đổi này rất tiện khi tra cứu sản phẩm theo mã, ánh xạ người dùng theo ID hoặc cộng số lượng theo danh mục. Tuy nhiên, nó đi kèm hai quyết định thiết kế quan trọng: **làm gì khi nhiều phần tử tạo ra cùng một khóa** và **dùng loại `Map` nào để lưu kết quả**.

Hai quyết định đó không chỉ ảnh hưởng đến cú pháp. Nếu không xử lý khóa trùng, `toMap` có thể ném `IllegalStateException`. Nếu chọn chính sách “giữ bản ghi cuối” không có căn cứ, ta có thể làm mất dữ liệu quan trọng. Nếu mặc định `HashMap` rồi dựa vào thứ tự in ra, ứng dụng có thể hoạt động khác kỳ vọng. Và nếu một hàm gộp phụ thuộc trạng thái ngoài, chuyển sang parallel stream có thể làm kết quả thiếu ổn định.

Trong chương **Collector** của module **FUNCTIONAL_PROGRAMMING**, ta học cách xem `toMap` như một phép **gấp/thu gom dữ liệu có hợp đồng**: quy tắc tạo khóa, quy tắc gộp giá trị, loại cấu trúc lưu trữ và ranh giới tác dụng phụ phải rõ ràng. Các ví dụ sử dụng Java 8 làm nền tảng; nơi nào dùng API mới hơn sẽ ghi rõ phiên bản.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các overload của `Collectors.toMap` và biết chính xác khi nào khóa trùng gây lỗi.
2. Thiết kế chính sách **từ chối**, **giữ trước**, **giữ sau**, **cộng/gộp** hoặc **giữ mọi giá trị** cho khóa trùng.
3. Hiểu sự khác nhau giữa **khóa trùng theo `equals`/`hashCode`**, khóa trùng do chuẩn hóa và khóa tương đương theo `Comparator`.
4. Lựa chọn `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentHashMap` hoặc Map không cho sửa theo nhu cầu.
5. Đánh giá `mergeFunction` theo tính kết hợp, tính thuần khiết, thứ tự luồng và hành vi khi chạy song song.
6. Phân biệt `toMap`, `groupingBy`, `toConcurrentMap` và `toUnmodifiableMap`.
7. Kiểm soát `null`, mutable keys/values, chi phí bộ nhớ và kiểm thử những trường hợp biên.

## 1. Bài toán: biến danh sách sản phẩm thành bảng tra cứu

Giả sử mỗi sản phẩm có mã `sku`, tên và số lượng trong kho. Ta biểu diễn bằng một lớp dữ liệu chỉ đọc ở mức API, tương thích Java 8:

```java
import java.util.Objects;

final class Product {
    private final String sku;
    private final String name;
    private final int stock;

    Product(String sku, String name, int stock) {
        this.sku = Objects.requireNonNull(sku, "sku");
        this.name = Objects.requireNonNull(name, "name");
        if (stock < 0) {
            throw new IllegalArgumentException("Stock không được âm");
        }
        this.stock = stock;
    }

    String getSku()   { return sku; }
    String getName()  { return name; }
    int getStock()    { return stock; }
}
```

Với dữ liệu không trùng mã:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

List<Product> products = Arrays.asList(
        new Product("SKU-A", "Bút", 12),
        new Product("SKU-B", "Sổ", 8)
);

Map<String, Product> bySku = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));

System.out.println(bySku.get("SKU-A").getName()); // Bút
```

Các thành phần ở đây:

- `Product::getSku` là **key mapper**: `Product → String`.
- `Function.identity()` là **value mapper**: giữ nguyên `Product` làm giá trị.
- `toMap` tạo `Map<String,Product>` và đưa mỗi phần tử vào khóa tương ứng.

Khi đầu vào có **hai sản phẩm cùng `sku`**, việc lựa chọn một bản ghi nào không còn là chi tiết kỹ thuật; đó là một **quyết định nghiệp vụ**.

## 2. Các overload của `Collectors.toMap`

Trong Java 8 trở lên, ba dạng thường dùng là:

```java
// 1. Chỉ có keyMapper và valueMapper:
toMap(keyMapper, valueMapper)

// 2. Chỉ định cách gộp khi khóa trùng:
toMap(keyMapper, valueMapper, mergeFunction)

// 3. Chỉ định cả cách gộp và nhà cung cấp Map:
toMap(keyMapper, valueMapper, mergeFunction, mapFactory)
```

Các chữ ký khái quát:

```java
static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper
);

static <T, K, U> Collector<T, ?, Map<K, U>> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction
);

static <T, K, U, M extends Map<K, U>>
Collector<T, ?, M> toMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction,
        Supplier<M> mapFactory
);
```

Đây là **chữ ký minh họa về kiểu**, không phải mã đặt trực tiếp vào một lớp Java mà thiếu `Collectors.` và các import cần thiết.

| Dạng | Khóa trùng | Chọn loại Map? | Kết quả |
|---|---|---|---|
| Hai tham số | Ném `IllegalStateException` | Không | `Map<K,U>` |
| Ba tham số | Gọi `mergeFunction` | Không | `Map<K,U>` |
| Bốn tham số | Gọi `mergeFunction` | **Có** | `M extends Map<K,U>` |

**Quan trọng:** hai overload đầu không cam kết lớp `Map` cụ thể, thứ tự duyệt, khả năng đồng bộ hoặc khả năng sửa kết quả. Không được thiết kế nghiệp vụ dựa trên việc một phiên bản JDK hiện tại tình cờ dùng `HashMap` theo cách bạn quan sát được.

## 3. Khóa trùng: mặc định của `toMap` là báo lỗi

Xét dữ liệu:

```java
List<Product> duplicated = Arrays.asList(
        new Product("SKU-A", "Bút xanh", 10),
        new Product("SKU-A", "Bút đỏ", 5)
);
```

Nếu dùng dạng hai tham số:

```java
Map<String, Product> invalid = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));

// Ném IllegalStateException vì hai phần tử cho cùng khóa "SKU-A".
```

Vì sao mặc định lại ném lỗi? Khi chưa khai báo chính sách, Java **không biết** nên giữ sản phẩm nào. Việc tự động ghi đè có thể khiến hệ thống **mất dữ liệu mà không nhận ra**. Ném lỗi là một lựa chọn phù hợp nếu hợp đồng nói rằng mỗi khóa **bắt buộc duy nhất**.

Đừng viết kiểm thử phụ thuộc vào nguyên văn **thông điệp của ngoại lệ**: nội dung thông điệp đã thay đổi giữa các phiên bản JDK và không nên được coi là giao thức nghiệp vụ ổn định. Hãy kiểm thử loại lỗi hoặc chuyển nó thành lỗi miền dữ liệu có kiểu tại ranh giới thích hợp.

### 3.1. “Trùng khóa” được xác định thế nào?

Với cấu trúc hash thông thường, hai khóa được xem là cùng khóa theo hợp đồng `equals` và `hashCode`. Hai chuỗi khác đối tượng nhưng có cùng nội dung vẫn là một khóa:

```java
String first = new String("SKU-A");
String second = new String("SKU-A");

System.out.println(first == second);      // false
System.out.println(first.equals(second)); // true
```

Không thể dựa vào `==` của hai đối tượng khóa để quyết định có trùng hay không. Ngoài ra, nếu dùng một loại `Map` khác như `TreeMap` với comparator, **quy tắc nhận diện khóa tương đương có thể dựa trên comparator**, sẽ được phân tích ở phần sau.

### 3.2. Khóa trùng cũng có thể sinh ra sau khi chuẩn hóa

```java
import java.util.Locale;

List<Product> raw = Arrays.asList(
        new Product(" sku-a ", "Bút", 10),
        new Product("SKU-A", "Sổ", 5)
);

Map<String, Product> byNormalizedSku = raw.stream()
        .collect(Collectors.toMap(
                product -> product.getSku()
                        .trim()
                        .toUpperCase(Locale.ROOT),
                Function.identity()
        ));

// Cả hai khóa trở thành "SKU-A" => IllegalStateException.
```

Việc chuẩn hóa là hợp lý khi miền dữ liệu quy định mã không phân biệt hoa/thường hoặc khoảng trắng. Nhưng **chuẩn hóa có thể gom hai bản ghi khác nhau vào một khóa logic**, nên chính sách xung đột phải được quyết định sau khi biết ý nghĩa của phép chuẩn hóa.

## 4. Chính sách 1 — Từ chối khóa trùng

Nếu `sku` là khóa duy nhất được bảo đảm bởi hợp đồng dữ liệu, hãy giữ dạng hai tham số để nhận biết nguồn sai:

```java
static Map<String, Product> indexUniqueProducts(
        List<Product> source
) {
    return source.stream().collect(Collectors.toMap(
            Product::getSku,
            Function.identity()
    ));
}
```

Khi gặp khóa trùng, quá trình thu gom **thất bại**, không trả một Map hoàn chỉnh cho người gọi. Từ đó, tầng tiếp nhận dữ liệu có thể quyết định báo lỗi, yêu cầu sửa dữ liệu hoặc ghi nhận sự cố.

### 4.1. Đừng âm thầm biến lỗi dữ liệu thành “giữ bản ghi cuối”

Ví dụ một sổ đăng ký giao dịch mà mỗi ID phải duy nhất: giữ bản ghi sau có thể xóa thông tin quan trọng của bản ghi trước. Nếu trùng là vi phạm tính toàn vẹn, **từ chối** thường tốt hơn “đoán” ý định.

### 4.2. Nếu cần thông báo chứa chính khóa bị trùng

`mergeFunction` của `toMap` nhận **hai giá trị `U`**, không nhận tham số khóa `K`. Vì thế không nên giả định có thể truy cập khóa một cách tổng quát từ chữ ký:

```java
// mergeFunction chỉ thấy firstValue, secondValue:
// (firstValue, secondValue) -> ...
```

Nếu muốn lỗi có khóa cụ thể, có thể:

- Kiểm tra/chuẩn hóa dữ liệu bằng một bước validation trả lỗi có cấu trúc trước khi xây Map.
- Dùng `groupingBy` để phát hiện những nhóm có nhiều phần tử khi dữ liệu và bộ nhớ cho phép.
- Dùng một thao tác duyệt có kiểm soát và `putIfAbsent` để báo khóa cụ thể (xem phần 13).

Không nên cố lồng logic phản ánh toàn bộ trạng thái ứng dụng vào một `mergeFunction` chỉ để có một thông báo đẹp.

## 5. Chính sách 2 — Giữ giá trị đầu tiên

Khi quy tắc nghiệp vụ nói “bản ghi xuất hiện trước có ưu tiên”, ta truyền một hàm gộp:

```java
Map<String, Product> keepFirst = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first
        ));

System.out.println(keepFirst.get("SKU-A").getName());
// Bút xanh
```

Hàm `(first, ignored) -> first` có nghĩa là **khi một khóa đã có giá trị, giữ giá trị có trước trong thứ tự gộp**. Với nguồn `List` và Stream có thứ tự, đây là cách biểu diễn quy tắc ưu tiên theo thứ tự gặp phần tử.

**Cần phân biệt “đầu tiên trong danh sách” với “đầu tiên theo thời gian kinh doanh”.** Nếu dữ liệu nhập vào không có thứ tự cố định hoặc đến từ `Set` không bảo đảm encounter order, “đầu tiên” có thể không ổn định. Nếu bản ghi ưu tiên theo thời gian tạo, hãy so sánh một **trường thời gian có hợp đồng rõ**, không suy đoán từ vị trí bất kỳ trong luồng.

### 5.1. Hàm giữ trước có tính kết hợp nhưng không giao hoán

Với phép `chooseFirst(a,b) = a`:

\[
\operatorname{chooseFirst}(
  \operatorname{chooseFirst}(a,b),c)=a
\]

và:

\[
\operatorname{chooseFirst}(
  a,\operatorname{chooseFirst}(b,c))=a.
\]

Hai cách nhóm cho cùng kết quả, nên phép gộp này **có tính kết hợp**. Nhưng đổi thứ tự `a` và `b` sẽ đổi giá trị được chọn, tức **không giao hoán**. Vì vậy hợp đồng về **thứ tự gặp phần tử** vẫn quan trọng.

## 6. Chính sách 3 — Giữ giá trị cuối cùng

Nếu quy tắc nói “bản ghi sau ghi đè bản ghi trước”, có thể dùng:

```java
Map<String, Product> keepLast = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (ignored, last) -> last
        ));

System.out.println(keepLast.get("SKU-A").getName());
// Bút đỏ
```

Giữ cuối cùng cũng **có tính kết hợp**, nhưng **không giao hoán**. Tương tự chính sách giữ trước, nó chỉ có ý nghĩa xác định khi thứ tự dữ liệu được bảo đảm theo một hợp đồng phù hợp.

### 6.1. “Mới nhất” không nhất thiết là “đứng cuối Stream”

Nếu bản ghi cần được chọn theo `updatedAt`, thứ tự phần tử trong luồng có thể không phản ánh thời điểm cập nhật:

```java
// Ví dụ về ý tưởng khi Product có getter getUpdatedAt():
// (a, b) -> a.getUpdatedAt().isAfter(b.getUpdatedAt()) ? a : b
```

Đoạn trên chỉ là ý tưởng, chưa hoàn chỉnh cho trường hợp **thời điểm bằng nhau**. Nếu phép gộp dùng “chọn mới nhất”, cần quy tắc phá hòa **ổn định** để mọi cách nhóm hoặc thứ tự thực thi không làm kết quả bất ngờ. Có thể so sánh cặp `(updatedAt, uniqueId)` theo một thứ tự tổng quát và chọn phần tử lớn nhất theo thứ tự đó.

**Lưu ý:** nếu không có thứ tự hoàn toàn xác định, parallel stream không biến một chính sách mơ hồ thành đúng đắn. Cần xác định ý nghĩa “mới nhất” trước.

## 7. Chính sách 4 — Kết hợp giá trị theo phép toán nghiệp vụ

Nhiều trường hợp khóa trùng **không phải lỗi**. Nếu hai dòng cùng mã sản phẩm biểu diễn lượng tồn kho từ hai kho hàng, ta có thể muốn **cộng số lượng**:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> stockBySku = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                Integer::sum
        ));

System.out.println(stockBySku.get("SKU-A")); // 15
```

`Product::getStock` là value mapper `Product → Integer`; `Integer::sum` gộp hai lượng tồn cùng khóa. Kết quả kiểu `Map<String,Integer>` phù hợp hơn một Map chỉ chứa một `Product` nếu nghiệp vụ thật sự muốn tổng số lượng.

### 7.1. Tính kết hợp của phép gộp

Với mỗi khóa, nhiều giá trị có thể được gộp theo các cách đặt ngoặc khác nhau, nhất là khi xử lý song song. Ta cần phép gộp có tính kết hợp:

\[
\operatorname{merge}(\operatorname{merge}(a,b),c)
=\operatorname{merge}(a,\operatorname{merge}(b,c)).
\]

Phép cộng số nguyên Java có tính kết hợp theo ngữ nghĩa số học modulo của kiểu máy; nhưng **tràn `int` có thể làm sai tổng tồn kho theo nghiệp vụ**. Nếu tổng có thể lớn, cân nhắc `Long::sum` với giá trị `long`, `Math.addExact` kèm chính sách lỗi, hoặc `BigInteger` khi thật sự cần số chính xác tùy ý.

Ví dụ dùng `BigInteger`:

```java
import java.math.BigInteger;

Map<String, BigInteger> stockExact = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                p -> BigInteger.valueOf(p.getStock()),
                BigInteger::add
        ));
```

`BigInteger` là kiểu giá trị bất biến, nên phép gộp trả giá trị mới thay vì sửa đối tượng tích lũy được chia sẻ.

### 7.2. Gộp thông tin có nhiều trường

Nếu nhiều bản ghi được gom thành một báo cáo gồm tổng số lượng và số bản ghi, hãy tạo một kiểu giá trị kết hợp rõ ràng:

```java
final class StockStats {
    final long totalStock;
    final long rowCount;

    StockStats(long totalStock, long rowCount) {
        this.totalStock = totalStock;
        this.rowCount = rowCount;
    }

    static StockStats from(Product product) {
        return new StockStats(product.getStock(), 1L);
    }

    static StockStats combine(StockStats a, StockStats b) {
        return new StockStats(
                a.totalStock + b.totalStock,
                a.rowCount + b.rowCount
        );
    }
}

Map<String, StockStats> statsBySku = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                StockStats::from,
                StockStats::combine
        ));
```

Khi hai trường được cộng độc lập, phép gộp là tích của hai phép cộng có tính kết hợp, trong miền số không làm sai hợp đồng nghiệp vụ. Việc tạo **giá trị thống kê mới** giúp tránh sửa một đối tượng accumulator đang được chia sẻ.

### 7.3. Đừng dùng phép gộp sai luật

```java
Map<String, Integer> wrong = duplicated.parallelStream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                (a, b) -> a - b // Không kết hợp.
        ));
```

Phép trừ không có tính kết hợp:

\[
(10-5)-2=3,\qquad 10-(5-2)=7.
\]

Nếu thứ tự nhóm thay đổi, kết quả thay đổi. Không nên dựa vào một lần chạy tuần tự cho ra số “hợp lý” để kết luận collector đúng khi song song.

## 8. Chính sách 5 — Giữ mọi giá trị thay vì ép chọn một

Nếu một `sku` thật sự có nhiều bản ghi hợp lệ và người gọi cần **tất cả bản ghi**, giải pháp không phải lúc nào cũng là `toMap`.

Sử dụng `groupingBy`:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<Product>> productsBySku = duplicated.stream()
        .collect(Collectors.groupingBy(Product::getSku));

System.out.println(productsBySku.get("SKU-A").size()); // 2
```

`groupingBy` tạo **một danh sách cho mỗi khóa**. Trường hợp này không có xung đột cần giải quyết bằng việc chọn một giá trị; kết quả mô hình hóa chính xác quan hệ **một khóa → nhiều sản phẩm**.

### 8.1. Chọn Map có thứ tự cho `groupingBy`

```java
import java.util.LinkedHashMap;

Map<String, List<Product>> groupedInKeyOrder =
        duplicated.stream().collect(Collectors.groupingBy(
                Product::getSku,
                LinkedHashMap::new,
                Collectors.toList()
        ));
```

`LinkedHashMap` lưu thứ tự duyệt theo thứ tự chèn khóa trong ví dụ tuần tự. Còn `Collectors.toList()` **không cam kết trả danh sách không cho sửa**; nếu cần snapshot bất biến, hãy sao chép ở ranh giới trả kết quả.

### 8.2. `toMap` khác `groupingBy` khi nào?

| Ý định nghiệp vụ | API thường phù hợp |
|---|---|
| Mỗi khóa **bắt buộc duy nhất** | `toMap(key,value)`: trùng gây lỗi |
| Mỗi khóa lấy **một bản ghi theo chính sách** | `toMap(key,value,merge)` |
| Mỗi khóa có **một giá trị tổng hợp** | `toMap(key,value,combine)` hoặc `groupingBy` downstream |
| Mỗi khóa có **nhiều bản ghi cần giữ nguyên** | `groupingBy(key)` |
| Chỉ cần số lượng phần tử mỗi nhóm | `groupingBy(key, counting())` |

Ví dụ đếm bản ghi theo khóa:

```java
Map<String, Long> countBySku = duplicated.stream()
        .collect(Collectors.groupingBy(
                Product::getSku,
                Collectors.counting()
        ));

System.out.println(countBySku.get("SKU-A")); // 2
```

Phải chọn mô hình **theo dữ liệu cần lưu**, không chỉ dựa vào việc phương thức nào ngắn hơn.

## 9. Chọn cấu trúc lưu trữ bằng overload bốn tham số

Khi cần loại Map cụ thể, dùng:

```java
Collectors.toMap(
        keyMapper,
        valueMapper,
        mergeFunction,
        mapFactory
)
```

`mapFactory` là `Supplier<M>`, chịu trách nhiệm tạo **Map mới để tích lũy**. Trong xử lý song song, collector có thể gọi supplier nhiều lần để tạo các container trung gian. Vì vậy supplier không nên trả lại **một Map mutable dùng chung** cho mọi lời gọi.

### 9.1. `HashMap`: tra cứu theo khóa, không hứa thứ tự

```java
import java.util.HashMap;

Map<String, Product> hashed = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                HashMap::new
        ));
```

`HashMap` thường phù hợp khi cần tra cứu nhanh theo khóa, không cần thứ tự duyệt. Trong điều kiện hashing tốt, thao tác tra cứu/chèn trung bình gần `O(1)`; chi phí phụ thuộc số phần tử, collisions và quá trình resize.

**Không được phụ thuộc vào thứ tự in ra của `HashMap`**, dù một tập dữ liệu nhỏ có vẻ luôn xuất hiện theo cùng thứ tự trên máy đang chạy.

### 9.2. `LinkedHashMap`: giữ thứ tự chèn khóa

```java
import java.util.LinkedHashMap;

Map<String, Product> ordered = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                LinkedHashMap::new
        ));

System.out.println(ordered.keySet()); // [SKU-A, SKU-B]
```

`LinkedHashMap` ở cấu hình mặc định duyệt theo **thứ tự chèn khóa**. Với nguồn `List` và Stream tuần tự, kết quả phù hợp khi báo cáo cần giữ thứ tự các **khóa xuất hiện lần đầu**.

Trong `LinkedHashMap` kiểu insertion-order, thay giá trị của một khóa đã có **không tự chuyển khóa ấy xuống cuối**. Vì vậy chính sách `(old,new) -> new` có thể giữ giá trị của bản ghi sau nhưng vị trí khóa vẫn gắn với lần chèn đầu.

Nếu hợp đồng phụ thuộc thứ tự và dùng `parallelStream`, cần kiểm tra collector, encounter order và quy tắc gộp phù hợp; chạy tuần tự thường dễ suy luận và kiểm thử hơn khi thứ tự là một phần trung tâm của yêu cầu.

### 9.3. `TreeMap`: khóa được sắp xếp

```java
import java.util.TreeMap;

Map<String, Product> sorted = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                TreeMap::new
        ));

System.out.println(sorted.keySet()); // [SKU-A, SKU-B]
```

`TreeMap` duyệt theo thứ tự sắp xếp của khóa: theo natural order hoặc `Comparator` được chỉ định. Các thao tác chính thường có độ phức tạp khoảng `O(log k)` khi có `k` khóa, đổi lại thứ tự duyệt có ý nghĩa rõ.

Nếu cần thứ tự ngược:

```java
Map<String, Product> reverseSorted = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (a, b) -> a,
                () -> new TreeMap<String, Product>(
                        java.util.Comparator.reverseOrder()
                )
        ));
```

Đừng chọn `TreeMap` chỉ vì nó “chuyên nghiệp hơn”. Nếu hệ thống chủ yếu tra cứu bằng khóa và không cần kết quả có thứ tự, `HashMap` hoặc `LinkedHashMap` có thể đơn giản/nhanh hơn.

### 9.4. So sánh lựa chọn cấu trúc

| Loại Map | Thứ tự duyệt | Tra cứu/chèn thường gặp | Trường hợp phù hợp |
|---|---|---|---|
| `HashMap` | Không bảo đảm | Trung bình gần `O(1)` | Index, tra cứu, không quan tâm thứ tự |
| `LinkedHashMap` | Thứ tự chèn, theo cấu hình mặc định | Trung bình gần `O(1)` | Xuất báo cáo theo thứ tự gặp khóa |
| `TreeMap` | Sắp xếp theo comparator/natural order | Khoảng `O(log k)` | Tra cứu theo khoảng khóa, kết quả sắp xếp |
| `ConcurrentHashMap` | Không có thứ tự duyệt toàn cục | Thiết kế cho truy cập đồng thời | Map cần hỗ trợ truy cập/cập nhật concurrent |

Các ước lượng là mô hình phổ biến, không phải cam kết latency cho mọi khóa, mọi môi trường hoặc tình huống tranh chấp.

## 10. Điểm tinh tế: `TreeMap` nhận diện khóa theo `Comparator`

Ở `HashMap`, hai khóa logic được so sánh bằng `equals` và `hashCode`. Còn `TreeMap` dùng `compare(a,b) == 0` để quyết định hai khóa có cùng vị trí trong cây.

Ví dụ, comparator không phân biệt hoa/thường:

```java
import java.util.TreeMap;

List<Product> mixedCase = Arrays.asList(
        new Product("sku-a", "Bút", 10),
        new Product("SKU-A", "Sổ", 5)
);

Map<String, Product> caseInsensitive = mixedCase.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (first, ignored) -> first,
                () -> new TreeMap<String, Product>(
                        String.CASE_INSENSITIVE_ORDER
                )
        ));

System.out.println(caseInsensitive.size()); // 1
```

Hai chuỗi `"sku-a"` và `"SKU-A"` **không bằng nhau theo `String.equals`**, nhưng comparator trả `0`. `TreeMap` xem chúng là cùng khóa cho thao tác lưu trữ, nên `mergeFunction` được áp dụng.

### 10.1. Hợp đồng nhất quán với `equals`

Một comparator dùng trong sorted map nên **nhất quán với `equals`** nếu muốn cấu trúc tuân theo đầy đủ cách hiểu thông thường của hợp đồng `Map`. Một `TreeMap` dùng comparator không nhất quán vẫn có thể vận hành theo comparator, nhưng cách nó nhận diện “trùng khóa” sẽ **khác** những collection dùng `equals`.

Nếu nghiệp vụ muốn mã không phân biệt hoa/thường, có thể chọn một trong hai hướng:

1. **Chuẩn hóa khóa ở key mapper**, ví dụ `trim().toUpperCase(Locale.ROOT)`, rồi dùng HashMap hoặc LinkedHashMap.
2. **Dùng comparator phù hợp** trong TreeMap và công bố rõ quy tắc đồng nhất khóa.

Không nên trộn nhiều chính sách đồng nhất không tương thích ở các tầng, vì cùng một dữ liệu có thể bị coi là duy nhất ở tầng này và trùng ở tầng khác.

### 10.2. Mutable key là rủi ro kể cả khi Map không sửa

Nếu đối tượng khóa có trường dùng trong `equals`/`hashCode` hoặc `compareTo` mà bị sửa sau khi đưa vào Map, tra cứu có thể sai hoặc không còn tìm được khóa. Hãy ưu tiên **kiểu khóa bất biến** như `String`, `UUID`, enum hoặc một value object được thiết kế bất biến và có các phương thức so sánh đúng hợp đồng.

## 11. Khóa và giá trị `null`: phải có chính sách rõ ràng

`toMap` không phải nơi an toàn để “cứ trả `null` rồi tính sau”. Nhiều cài đặt và overload dùng cơ chế không chấp nhận giá trị `null`, còn mapFactory có thể chọn loại Map từ chối cả khóa `null`.

### 11.1. Value mapper trả `null`

```java
// Không nên dùng:
// Collectors.toMap(
//     Product::getSku,
//     product -> null
// )
```

Đối với `Collectors.toMap` trong các JDK phổ biến, value mapper trả `null` có thể ném `NullPointerException`. Hãy thiết kế dữ liệu sao cho **giá trị có ý nghĩa tường minh**; đừng dựa vào khả năng một `Map` cụ thể cho phép giá trị null rồi cho rằng collector cũng chấp nhận.

Nếu kết quả có thể thiếu giá trị, các lựa chọn thường gồm:

- **Lọc** phần tử thiếu nếu việc bỏ chúng là hợp đồng hợp lệ.
- Trả một kiểu dữ liệu thể hiện **giá trị thiếu** như `Optional<V>` ở lớp biên thích hợp, với quy tắc không dùng chính `null` làm value.
- Tách trường hợp không hợp lệ thành một bước validation trả lỗi có cấu trúc trước khi thu gom.

### 11.2. Key mapper trả `null`

`HashMap` có thể chứa một khóa null, nhưng **không phải tất cả Map** đều cho phép. `TreeMap` với comparator tự nhiên và `ConcurrentHashMap` là những ví dụ cần xem xét; `toUnmodifiableMap` cũng từ chối null.

API `Collectors.toMap` không cam kết mọi lựa chọn Map đều hỗ trợ null key. Do đó, để API ổn định khi thay mapFactory, tốt nhất **không tạo khóa null**:

```java
Map<String, Product> safe = products.stream()
        .filter(product -> product.getSku() != null)
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity()
        ));
```

Trong ví dụ `Product` đã kiểm tra `sku` khác null ở constructor, nên `filter` này dư về mặt dữ liệu hiện tại; nó chỉ minh họa điểm kiểm tra biên. Với dữ liệu thực, việc bỏ phần tử có khóa null **có thể là làm mất dữ liệu**, nên chỉ lọc nếu nghiệp vụ cho phép; nếu không, hãy báo lỗi rõ ràng.

### 11.3. `mergeFunction` trả `null` có ý nghĩa đặc biệt

Trong những collector dùng `Map.merge` để xử lý giá trị trùng, **giá trị trả về `null` từ merge function có thể khiến entry hiện tại bị loại bỏ**:

```java
// Không nên dùng khi muốn "giữ null":
// (previous, current) -> null
```

Đây không phải cách lưu một cặp `key → null`. Sau khi entry bị xóa, một phần tử đến sau với cùng khóa có thể tạo lại entry. Muốn biểu diễn “đã hủy” hoặc “giá trị không tồn tại”, hãy chọn **kiểu giá trị với nhãn rõ**, thay vì khai thác `null` như một mã điều khiển ngầm.

## 12. Parallel Stream và hợp đồng của `mergeFunction`

Khi thu gom song song, các phần dữ liệu có thể được gom vào nhiều Map trung gian rồi **kết hợp**. Những phép gộp phụ thuộc số lần gọi, thứ tự thread hoặc trạng thái ngoài có thể tạo kết quả bất ngờ.

### 12.1. Merge function nên thuần khiết

Một phép gộp tốt:

```java
java.util.function.BinaryOperator<BigInteger> combineStock =
        BigInteger::add;
```

Với cùng hai giá trị, nó trả kết quả như nhau, không sửa nguồn và không có tác dụng phụ. Phép cộng `BigInteger` có tính kết hợp theo giá trị toán học.

Một phép gộp rủi ro:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.BinaryOperator<Integer> unstable =
        (a, b) -> {
            counter.incrementAndGet(); // Tác dụng phụ.
            return a + b;
        };
```

Nếu log, cấp số thứ tự, ghi hóa đơn hoặc gửi email bên trong `mergeFunction`, số lần và lịch gọi có thể phụ thuộc cách phân chia/cấu trúc dữ liệu. **Không nên dùng nó như một điểm phát tác dụng phụ được bảo đảm gọi đúng một lần**.

### 12.2. Cần kết hợp, chưa chắc cần giao hoán

Với nguồn có **encounter order**, phép giữ trước hoặc giữ sau có thể tạo kết quả theo thứ tự gặp phần tử khi collector tuân hợp đồng Stream có thứ tự. Tuy nhiên, nếu ý nghĩa nghiệp vụ không được phép thay đổi theo thứ tự, hãy chọn phép gộp **giao hoán** hoặc xây một quy tắc so sánh/tie-break rõ ràng.

| Merge function | Kết hợp? | Giao hoán? | Ý nghĩa |
|---|---|---|---|
| `Integer::sum` | Có trong miền `int` modulo | Có | Cộng hai lượng |
| `(a,b) -> a` | Có | Không | Giữ phía trước |
| `(a,b) -> b` | Có | Không | Giữ phía sau |
| `Integer::max` | Có | Có | Lấy số lớn hơn |
| `(a,b) -> a-b` | **Không** | Không | Phép gộp sai luật |
| Nối chuỗi `String::concat` | Có | Không | Ghép theo thứ tự |

Tính chất **kết hợp** giúp đổi cách nhóm không đổi giá trị. Tính **giao hoán** giúp đổi thứ tự hai toán hạng không đổi giá trị. Khi dữ liệu có thời điểm/tầm ưu tiên, có thể dùng phép chọn giá trị lớn nhất theo comparator ổn định thay vì dựa vào “đến cuối”.

### 12.3. Không tạo Map trung gian dùng chung giữa các worker

Sai lầm:

```java
Map<String, Integer> shared = new java.util.HashMap<>();

// Phản ví dụ — KHÔNG dùng:
// Collectors.toMap(
//     Product::getSku,
//     Product::getStock,
//     Integer::sum,
//     () -> shared
// )
```

`Supplier` của collector có thể được gọi nhiều lần. Trả lại **cùng một HashMap** làm mất tính độc lập giữa các container từng phần và có thể dẫn đến race hoặc tự gộp dữ liệu với chính nó.

Chọn `HashMap::new`, `LinkedHashMap::new` hoặc `TreeMap::new` để mỗi lần supplier trả **một instance mới**.

## 13. Khi cần báo khóa trùng cụ thể: kiểm tra ở ranh giới

Đôi khi yêu cầu là “nếu có mã trùng, phải báo chính mã đó” chứ không chỉ nhận một `IllegalStateException`. Trong trường hợp dữ liệu tuần tự và cần kiểm soát lỗi rõ ràng, có thể viết một thao tác duyệt riêng:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

static Map<String, Product> indexOrFail(List<Product> products) {
    Map<String, Product> result = new LinkedHashMap<>();

    for (Product product : products) {
        String key = product.getSku();

        if (result.containsKey(key)) {
            throw new IllegalArgumentException(
                    "Mã sản phẩm bị trùng: " + key
            );
        }

        result.put(key, product);
    }

    return result;
}
```

Đây là một **imperative shell nhỏ có nhiệm vụ rõ**, còn phép chuẩn hóa/validation có thể được tách thành hàm thuần khiết. Không cần ép mọi thao tác vào `toMap` nếu cách khác diễn đạt **hợp đồng lỗi tốt hơn**.

Ví dụ ở trên trả một `LinkedHashMap` mutable. Nếu người gọi không được phép sửa kết quả, trong Java 10+ có thể trả:

```java
return Map.copyOf(result);
```

nhưng `Map.copyOf` **không bảo đảm giữ thứ tự lặp của `LinkedHashMap`** và không chấp nhận `null`. Nếu cần vừa giữ thứ tự chèn vừa chặn sửa qua kết quả, có thể dùng bản sao riêng:

```java
return java.util.Collections.unmodifiableMap(
        new LinkedHashMap<>(result)
);
```

Vẫn cần xem xét **bất biến của đối tượng `Product`** và yêu cầu nhất quán khi nguồn bị sửa đồng thời.

### 13.1. Chuyển lỗi thành kiểu kết quả tại biên ứng dụng

Nếu trùng khóa là lỗi dữ liệu **dự kiến**, có thể chọn kiểu `Result<Map<K,V>, DuplicateKeyError>` hoặc `Either` (tự định nghĩa hoặc dùng thư viện phù hợp) để đưa khả năng thất bại vào chữ ký. Cách này khiến luồng nghiệp vụ không phải dựa vào `try/catch` cho mọi trường hợp.

Trái lại, nếu khóa trùng là lỗi vi phạm bất biến nội bộ “không bao giờ được xảy ra”, ném ngoại lệ để báo lỗi lập trình hoặc dữ liệu không nhất quán có thể phù hợp. Cách chọn phải dựa trên **hợp đồng của hệ thống**, không phải sở thích cá nhân về syntax.

## 14. `toConcurrentMap` khi cần collector concurrent

Java còn có họ `Collectors.toConcurrentMap`, được thiết kế để thu gom vào một **`ConcurrentMap`**:

```java
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, Integer> parallelStock =
        duplicated.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Product::getSku,
                        Product::getStock,
                        Integer::sum
                ));

System.out.println(parallelStock.get("SKU-A")); // 15
```

Khác biệt quan trọng:

- `toConcurrentMap` tạo một **concurrent, unordered collector**. Trong trường hợp song song, các worker có thể tích lũy vào cấu trúc concurrent theo hợp đồng collector.
- Khi có duplicate keys, vẫn cần chính sách merge.
- Với `ConcurrentHashMap` (loại thường dùng), `null` không được chấp nhận làm khóa hoặc giá trị.
- Kết quả kiểu `ConcurrentMap` không có nghĩa mọi thao tác đa bước của nghiệp vụ (đọc rồi sửa nhiều khóa) là nguyên tử.
- **Unordered** nghĩa không bảo đảm ưu tiên “bản ghi đến trước” theo encounter order khi quyết định giữ trước/giữ sau.

Vì vậy, với dữ liệu có khóa trùng và chính sách “giữ trước/giữ sau”, `toConcurrentMap` thường **không phù hợp** nếu người dùng cần ưu tiên theo thứ tự nguồn. Các phép gộp **không nhạy thứ tự** như tổng, min, max thường là ứng viên tốt hơn.

### 14.1. Overload bốn tham số của `toConcurrentMap`

```java
ConcurrentMap<String, Integer> explicitConcurrent =
        duplicated.parallelStream()
                .collect(Collectors.toConcurrentMap(
                        Product::getSku,
                        Product::getStock,
                        Integer::sum,
                        java.util.concurrent.ConcurrentHashMap::new
                ));
```

Supplier phải trả một loại `ConcurrentMap` phù hợp, không phải một `HashMap` thông thường.

**Không cần dùng toConcurrentMap chỉ vì Stream có `parallel()`.** `toMap` vẫn có thể thu gom parallel bằng các Map trung gian rồi gộp; nếu số lượng khóa ít và phải merge nhiều, chi phí của mỗi thiết kế khác nhau. Hãy đo trên dữ liệu thật thay vì mặc định phiên bản concurrent nhanh hơn.

## 15. `toUnmodifiableMap` và giới hạn của “bất biến”

Từ **Java 10**, `Collectors.toUnmodifiableMap` cung cấp kết quả không cho phép sửa qua Map được trả về:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Product> readonly = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::getSku,
                Function.identity()
        ));

// readonly.put("SKU-C", new Product("SKU-C", "Tẩy", 2));
// Ném UnsupportedOperationException.
```

Giống `toMap` dạng hai tham số, duplicate keys gây `IllegalStateException`; có overload nhận `mergeFunction` nếu trùng được phép. `toUnmodifiableMap` cũng **từ chối khóa và giá trị null**.

### 15.1. Không cho sửa Map khác với bất biến sâu

Một Map không cho `put` hoặc `remove` vẫn có thể chứa các đối tượng giá trị mutable. Nếu một `Product` có setter, thay đổi đối tượng đó qua tham chiếu khác vẫn được nhìn thấy qua Map.

Trong lớp `Product` ở phần đầu, các trường là `final` và không có setter, đồng thời các trường là `String` và `int`. Vì vậy dữ liệu này ổn định qua API đã mô tả. Với kiểu giá trị chứa `List` hoặc object mutable, cần **defensive copy** ở độ sâu thích hợp.

### 15.2. Muốn snapshot không cho sửa trong Java 8

`Collectors.toUnmodifiableMap` chưa có trong Java 8. Có thể thu gom vào Map có quyền sở hữu rõ, rồi bọc bản sao:

```java
Map<String, Product> mutable = products.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Function.identity(),
                (a, b) -> a,
                LinkedHashMap::new
        ));

Map<String, Product> readonlySnapshot =
        java.util.Collections.unmodifiableMap(
                new LinkedHashMap<>(mutable)
        );
```

Khi `mutable` thay đổi về sau, cấu trúc `readonlySnapshot` **không thay đổi theo** nhờ bản sao backing riêng. Ngược lại, `Collections.unmodifiableMap(mutable)` chỉ tạo **view sống**, có thể phản ánh thay đổi vào `mutable`.

**Lưu ý:** `toUnmodifiableMap` không có overload `mapFactory` để chọn `LinkedHashMap`, và không hứa thứ tự duyệt cụ thể. Nếu muốn cả hai hợp đồng “không cho sửa” và “duyệt theo thứ tự chèn”, hãy chọn cách tạo Map cụ thể rồi bọc một bản sao như trên.

## 16. Hiệu năng, bộ nhớ và những đánh đổi

Với `n` phần tử và `k` khóa phân biệt, `toMap` thường cần bộ nhớ bậc `O(k)` để giữ các entry (không tính kích thước đối tượng giá trị đã có). Nhưng lựa chọn merge/mapFactory ảnh hưởng đáng kể đến công việc thực tế:

| Nhu cầu | Lựa chọn thường phù hợp | Đánh đổi |
|---|---|---|
| Index theo khóa, không quan tâm thứ tự | `HashMap` | Không có thứ tự duyệt được bảo đảm |
| Duyệt theo thứ tự gặp khóa | `LinkedHashMap` | Thêm chi phí theo dõi thứ tự |
| Luôn sắp xếp khóa | `TreeMap` | Thao tác thường `O(log k)` |
| Cần mọi bản ghi mỗi khóa | `groupingBy` | Lưu `O(n)` tham chiếu phần tử |
| Tổng/đếm theo khóa với dữ liệu song song | `toMap`/`toConcurrentMap` với merge đúng luật | Chi phí chia/gộp, tranh chấp, unordered |
| Kết quả không cho sửa | `toUnmodifiableMap` hoặc bản sao bọc | Chú ý Java version, `null`, thứ tự, phần tử |

### 16.1. Không đo hiệu năng bằng độ ngắn của biểu thức

`toMap` ba tham số ngắn hơn một vòng lặp, nhưng không tự nhanh hơn. `LinkedHashMap` dùng thêm bộ nhớ để duy trì liên kết thứ tự. `TreeMap` trả thứ tự khóa trực tiếp nhưng chèn có độ phức tạp khác hash map. Parallel collector có thể tốn công gộp nhiều Map trung gian.

Đối với dữ liệu nhỏ hoặc một thao tác duy nhất, **khả năng đọc và tính đúng đắn** thường quan trọng hơn một tối ưu chưa được đo. Với luồng lớn, hãy đo thời gian, cấp phát và tranh chấp trên dữ liệu đại diện.

### 16.2. Không dùng `HashMap` như bằng chứng về thứ tự ổn định

Một Map xuất hiện theo thứ tự giống đầu vào trên một phiên bản JDK không phải cam kết. Nếu UI, xuất báo cáo hay test snapshot cần thứ tự, hãy:

- Chọn `LinkedHashMap` cho thứ tự chèn;
- Chọn `TreeMap` cho thứ tự sắp xếp khóa;
- Hoặc sắp xếp rõ ràng ở bước xuất dữ liệu.

Không nên sửa test để “chấp nhận thứ tự ngẫu nhiên” nếu nghiệp vụ yêu cầu đúng thứ tự.

## 17. Kiểm thử hợp đồng của `toMap`

Nên kiểm tra những đường đi quan trọng, không chỉ ca dữ liệu đẹp:

1. **Không có khóa trùng:** mọi entry được tạo đúng.
2. **Có khóa trùng:** chính sách reject/first/last/merge hoạt động đúng.
3. **Chuẩn hóa khóa:** hai dạng viết khác nhau có được coi là trùng như yêu cầu không?
4. **Thứ tự:** nếu công bố thứ tự chèn hoặc sắp xếp, kết quả duyệt có đúng không?
5. **Nguồn rỗng:** kết quả là Map rỗng, không bất ngờ trả `null`.
6. **Null và dữ liệu lỗi:** xử lý theo hợp đồng, không âm thầm mất dữ liệu.
7. **Song song:** các phép merge có luật phù hợp; kết quả không phụ thuộc lịch chạy khi nghiệp vụ yêu cầu.
8. **Bất biến:** nếu Map được công bố là readonly, thao tác sửa bị từ chối và thay đổi nguồn không làm rò trạng thái cấu trúc.

### 17.1. Test khóa trùng ở mặc định

```java
boolean duplicateRejected = false;

try {
    duplicated.stream().collect(Collectors.toMap(
            Product::getSku,
            Function.identity()
    ));
} catch (IllegalStateException expected) {
    duplicateRejected = true;
}

if (!duplicateRejected) {
    throw new AssertionError("Khóa trùng chưa bị từ chối");
}
```

### 17.2. Test chính sách gộp

```java
Map<String, Integer> stock = duplicated.stream()
        .collect(Collectors.toMap(
                Product::getSku,
                Product::getStock,
                Integer::sum
        ));

if (stock.size() != 1 || stock.get("SKU-A") != 15) {
    throw new AssertionError("Tổng theo SKU bị sai");
}
```

Ở đây `stock.get("SKU-A") != 15` so sánh sau khi **unboxing** với literal `int`; phép kiểm tra an toàn trong ca cụ thể vì đã biết khóa có mặt. Khi code production có thể không có khóa, cần xử lý giá trị thiếu trước khi unbox để tránh `NullPointerException`.

### 17.3. Test thứ tự rõ ràng

```java
List<String> orderedKeys = new java.util.ArrayList<>(
        ordered.keySet()
);

if (!orderedKeys.equals(Arrays.asList("SKU-A", "SKU-B"))) {
    throw new AssertionError("Không giữ thứ tự chèn khóa");
}
```

Chỉ chạy kiểm thử này với một API có **hợp đồng thứ tự thực sự** (ví dụ dùng `LinkedHashMap`), không áp dụng cho `toMap` không chỉ định cấu trúc.

### 17.4. Test merge associativity trên dữ liệu mẫu

```java
java.util.function.BinaryOperator<Integer> merge =
        Integer::sum;

int a = 5;
int b = 3;
int c = 2;

int left = merge.apply(merge.apply(a, b), c);
int right = merge.apply(a, merge.apply(b, c));

if (left != right) {
    throw new AssertionError("Merge không kết hợp");
}
```

Kiểm thử trên một vài bộ dữ liệu **không chứng minh luật cho mọi giá trị**. Với quy tắc quan trọng, hãy dùng thêm kiểm thử tính chất (*property-based testing*) và lập luận về miền giá trị, lỗi tràn, xử lý `null` và luật tie-break.

## 18. Checklist thiết kế trước khi chọn collector

Trước khi dùng `Collectors.toMap` trong API công khai hoặc xử lý dữ liệu quan trọng, hãy tự hỏi:

1. **Khóa là gì?** Có bất biến, có thể null, cần chuẩn hóa không?
2. **Thế nào là trùng?** Theo `equals`/`hashCode` hay theo comparator riêng?
3. **Trùng có hợp lệ không?** Nếu không, nên báo lỗi thay vì che đi.
4. **Nếu hợp lệ, cần giữ gì?** Bản ghi trước, sau, bản lớn nhất, tổng hợp hay toàn bộ bản ghi?
5. **Có cần thứ tự kết quả không?** Thứ tự chèn, sắp xếp khóa hay không quan tâm?
6. **Loại Map nào phù hợp?** `HashMap`, `LinkedHashMap`, `TreeMap`, `ConcurrentMap` hay dạng readonly?
7. **Merge function có luật đúng không?** Kết hợp, thuần khiết, không phụ thuộc thread và không bất ngờ trả null?
8. **Dữ liệu có null hoặc mutable values không?** Cần validation hoặc defensive copy ở đâu?
9. **Có dùng parallel stream không?** Có bắt buộc kết quả độc lập với lịch thực thi không?
10. **Có API thể hiện đúng mô hình hơn không?** `groupingBy`, `counting`, vòng lặp validation hoặc một index chuyên dụng?

Một phép thu gom tốt nên làm người đọc hiểu được **mối quan hệ khóa/giá trị và chính sách xung đột** chỉ từ chữ ký, tên biến và những quy tắc được công bố. Tính đúng đắn của dữ liệu quan trọng hơn việc chỉ rút ngắn số dòng.

## 19. Bài tập tự kiểm tra

**Câu 1.** Vì sao `Collectors.toMap(Product::getSku, Function.identity())` ném ngoại lệ nếu hai sản phẩm có cùng SKU?

**Câu 2.** Viết `toMap` giữ sản phẩm xuất hiện **trước** khi trùng khóa; viết biến thể giữ sản phẩm xuất hiện **sau**.

**Câu 3.** Nếu hai dòng cùng SKU biểu diễn lượng tồn kho hai nơi, nên dùng `(a,b)->a`, `(a,b)->b` hay `Integer::sum`? Vì sao?

**Câu 4.** Vì sao chính sách “giữ sản phẩm ở cuối Stream” không nhất thiết tương đương “giữ sản phẩm được cập nhật mới nhất”?

**Câu 5.** Hãy chọn collector cho tình huống **mỗi SKU có nhiều bản ghi đều phải được giữ**. Kiểu kết quả nên là gì?

**Câu 6.** Bốn tham số của `toMap` dùng để làm gì? Đặt tên một supplier giúp giữ thứ tự chèn khóa.

**Câu 7.** `HashMap` và `LinkedHashMap` khác nhau thế nào nếu ứng dụng phải xuất danh sách theo thứ tự SKU được gặp lần đầu?

**Câu 8.** Dùng `TreeMap` với `String.CASE_INSENSITIVE_ORDER`, hai khóa `"abc"` và `"ABC"` có được xem là trùng không? Vì sao?

**Câu 9.** Nếu `mergeFunction` trả `null` khi gặp khóa trùng trong cơ chế `Map.merge`, kết quả có phải một entry có giá trị null không?

**Câu 10.** Vì sao `() -> sharedHashMap` là supplier nguy hiểm cho một parallel collector `toMap`?

**Câu 11.** `Collectors.toMap` có bảo đảm iteration order của Map hay không? Nếu cần sắp xếp khóa, nên chọn gì?

**Câu 12.** Hãy phân biệt `toMap`, `toConcurrentMap` và `toUnmodifiableMap` theo đồng thời, thứ tự và khả năng sửa.

**Câu 13.** Vì sao `(a,b) -> a-b` là merge function không phù hợp khi cần kết quả ổn định theo cách nhóm?

**Câu 14.** Một Map không cho sửa chứa đối tượng `MutableProduct`. Nếu nơi khác gọi `setStock`, Map đó có bất biến sâu không?

**Câu 15.** Nếu API cần báo chính khóa bị trùng bằng lỗi miền dữ liệu, vì sao đôi khi một bước validation hoặc vòng lặp với `containsKey` dễ hiểu hơn một `mergeFunction`?

<details>
<summary>Đáp án gợi ý</summary>

1. Dạng hai tham số không có chính sách gộp; khi key mapper tạo khóa đã tồn tại, collector từ chối bằng `IllegalStateException`.
2. Giữ trước: `toMap(Product::getSku, identity(), (a,b)->a)`. Giữ sau: `toMap(Product::getSku, identity(), (a,b)->b)`. Cần xét encounter order.
3. Dùng `Integer::sum` nếu mô hình nghiệp vụ thật sự muốn tổng hai số lượng; phải kiểm tra giới hạn/tràn số.
4. Thứ tự các phần tử trong Stream không bắt buộc phản ánh trường `updatedAt`. Cần so sánh thời điểm và quy tắc phá hòa ổn định.
5. `groupingBy(Product::getSku)` trả `Map<String,List<Product>>`.
6. Thêm `mapFactory` để chọn loại Map; `LinkedHashMap::new` giữ thứ tự chèn khóa trong trường hợp phù hợp.
7. `HashMap` không hứa thứ tự, `LinkedHashMap` mặc định giữ insertion order; dùng `LinkedHashMap` khi thứ tự là hợp đồng.
8. Có. `TreeMap` xem comparator trả `0` là cùng khóa; comparator này bỏ qua khác biệt hoa/thường.
9. Không. Với `Map.merge`, `null` từ remapping function có nghĩa xóa mapping hiện tại.
10. Supplier có thể được gọi nhiều lần trong xử lý song song; trả cùng Map làm mất độc lập giữa container trung gian và có nguy cơ race/sai dữ liệu.
11. Không. Dùng overload bốn tham số với `TreeMap::new` hoặc sắp xếp rõ ràng trước khi xuất.
12. `toMap` là collector Map thông thường, không cam kết order/mutability; `toConcurrentMap` là collector concurrent, unordered, tạo ConcurrentMap; `toUnmodifiableMap` (Java 10+) trả Map không cho sửa và từ chối null.
13. Vì `(a-b)-c` nói chung khác `a-(b-c)`, nên phép gộp không có tính kết hợp.
14. Không. Cấu trúc Map không cho sửa nhưng trạng thái phần tử vẫn có thể thay đổi; cần snapshot giá trị bất biến.
15. `mergeFunction` chỉ nhận hai giá trị chứ không nhận khóa. Một lượt kiểm tra tường minh có thể báo chính SKU và chọn chính sách lỗi rõ ràng hơn.

</details>

## Ghi nhớ

- `Collectors.toMap` cần **key mapper** và **value mapper**; nếu khóa trùng mà không có merge function, collector **ném lỗi**.
- Khóa trùng là **quyết định nghiệp vụ**: từ chối, giữ trước, giữ sau, kết hợp giá trị hoặc dùng `groupingBy` để giữ tất cả.
- Overload **bốn tham số** cho phép chọn `mapFactory`: `HashMap` để tra cứu, `LinkedHashMap` để giữ thứ tự chèn, `TreeMap` để sắp xếp khóa.
- Khóa được xem là trùng theo **quy tắc bình đẳng của Map được chọn**; `TreeMap` có thể xem hai khóa khác `equals` là tương đương theo comparator.
- Merge function cần **thuần khiết và có tính kết hợp** khi muốn gộp ổn định; nếu muốn độc lập với thứ tự, còn cần chính sách không nhạy thứ tự.
- `toConcurrentMap` khác `toMap` ở cơ chế concurrent/unordered; `toUnmodifiableMap` trả Map không cho sửa, **không tự làm phần tử bất biến sâu**.
- Đừng dựa vào `null` hay thứ tự HashMap tình cờ; hãy công bố rõ hợp đồng về **khóa, giá trị, lỗi, thứ tự và khả năng sửa**.
