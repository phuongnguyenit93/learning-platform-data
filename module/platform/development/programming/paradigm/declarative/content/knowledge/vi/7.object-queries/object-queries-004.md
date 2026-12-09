# Specification và hợp thành các điều kiện tìm kiếm

Trong **Declarative Programming (lập trình khai báo)**, truy vấn đối tượng có thể được mô tả bằng các điều kiện xác định đối tượng nào phù hợp với yêu cầu. Khi điều kiện tìm kiếm tăng lên, việc ghép nhiều biểu thức `if` hoặc viết lại bộ lọc ở nhiều nơi dễ tạo ra logic trùng lặp và khó kiểm thử. **Specification (đặc tả điều kiện)** giải quyết vấn đề này bằng cách đóng gói một quy tắc thành một đơn vị có thể đặt tên, tái sử dụng và kết hợp với quy tắc khác.

Một Specification trả lời câu hỏi: **đối tượng này có thỏa điều kiện hay không?** Ví dụ, sản phẩm được xem là phù hợp nếu đang kinh doanh, thuộc danh mục sách, còn hàng và có giá không vượt quá ngân sách. Mỗi điều kiện có thể được biểu diễn riêng; truy vấn cuối cùng được tạo bằng cách hợp thành các điều kiện đó với `AND`, `OR` hoặc `NOT`.

```mermaid
flowchart TD
    A[Đối tượng cần kiểm tra] --> B[Specification: đang hoạt động]
    A --> C[Specification: đúng danh mục]
    A --> D[Specification: giá trong ngân sách]
    A --> E[Specification: còn hàng]
    B --> F[AND: hợp thành điều kiện]
    C --> F
    D --> F
    E --> F
    F --> G{Đối tượng thỏa đặc tả?}
    G -->|Có| H[Giữ trong kết quả]
    G -->|Không| I[Loại khỏi kết quả]
```

Specification phù hợp với tư duy khai báo vì mã mô tả tiêu chí cần thỏa, còn nơi áp dụng tiêu chí quyết định cách duyệt đối tượng hoặc chuyển điều kiện thành truy vấn cho nguồn dữ liệu.

## 1. Từ điều kiện rời rạc đến Specification

Giả sử một ứng dụng bán hàng cần tìm sản phẩm theo các tiêu chí:

- Sản phẩm đang được bán.
- Sản phẩm thuộc một danh mục do người dùng chọn.
- Giá không vượt quá ngân sách.
- Số lượng tồn kho lớn hơn 0.
- Tên sản phẩm có chứa từ khóa tìm kiếm nếu người dùng nhập từ khóa.

Ta có thể viết trực tiếp các điều kiện:

```java
List<Product> result = products.stream()
    .filter(Product::isActive)
    .filter(product -> product.getCategory().equals("books"))
    .filter(product -> product.getPrice().compareTo(maxPrice) <= 0)
    .filter(product -> product.getStock() > 0)
    .filter(product -> product.getName().contains(keyword))
    .collect(Collectors.toList());
```

Cách viết này dùng được khi truy vấn đơn giản. Nhưng khi những quy tắc như “đang hoạt động”, “còn hàng” hoặc “giá trong ngân sách” xuất hiện ở nhiều màn hình, chúng dễ bị sao chép. Những phiên bản sao chép có thể dần khác nhau: nơi này quên kiểm tra tồn kho, nơi khác xử lý tên null, nơi khác dùng ngưỡng giá khác.

Ta có thể đóng gói từng quy tắc thành Specification:

```java
Specification<Product> active = product -> product.isActive();
Specification<Product> inStock = product -> product.getStock() > 0;
Specification<Product> withinBudget = product ->
    product.getPrice().compareTo(maxPrice) <= 0;
```

Sau đó ghép chúng thành một đặc tả lớn:

```java
Specification<Product> searchableProduct = active
    .and(inStock)
    .and(withinBudget);
```

Khi quy tắc được đặt tên, người đọc có thể hiểu mục đích của truy vấn mà không cần đọc lại mọi chi tiết triển khai ở từng nơi gọi.

## 2. Mô hình của Specification

Ở dạng đơn giản nhất, Specification là một vị từ (predicate) nhận một đối tượng và trả về `true` nếu đối tượng thỏa điều kiện:

\[
S(x) \in \{true, false\}
\]

Trong đó `S` là Specification và `x` là đối tượng cần đánh giá. Tập kết quả của một truy vấn trên tập đối tượng `D` là:

\[
Result = \{x \in D \mid S(x) = true\}
\]

Với Java, có thể định nghĩa một interface hàm như sau:

```java
@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
```

`T` là kiểu đối tượng mà Specification kiểm tra. `isSatisfiedBy` diễn đạt trực tiếp câu hỏi “candidate có thỏa đặc tả không?”. Nhờ `@FunctionalInterface`, ta có thể tạo Specification bằng lambda hoặc method reference.

Ví dụ:

```java
Specification<Product> active = Product::isActive;
Specification<Product> expensive = product ->
    product.getPrice().compareTo(new BigDecimal("1000000")) > 0;
```

Hai biến trên là hai đối tượng hàm riêng biệt. Chúng có thể được truyền vào service, tái sử dụng trong nhiều truy vấn hoặc kết hợp với các đặc tả khác.

## 3. Hợp thành bằng AND

Phép `AND` tạo một Specification mới chỉ thỏa khi cả hai Specification thành phần đều thỏa:

\[
(A \land B)(x) = A(x) \land B(x)
\]

Có thể thêm phương thức mặc định vào interface:

```java
import java.util.Objects;

@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }
}
```

Toán tử `&&` trong Java có tính short-circuit: nếu vế trái là `false`, vế phải không được gọi. Vì vậy, `A.and(B)` chỉ đánh giá `B` khi `A` đã đúng.

Ví dụ với sản phẩm:

```java
Specification<Product> active = Product::isActive;
Specification<Product> inStock = product -> product.getStock() > 0;
Specification<Product> priceAtMost = product ->
    product.getPrice().compareTo(new BigDecimal("500000")) <= 0;

Specification<Product> purchasable = active
    .and(inStock)
    .and(priceAtMost);
```

`purchasable` chỉ đúng khi sản phẩm đang hoạt động, còn hàng và giá không vượt 500.000. Ta có thể nối thêm điều kiện bằng cách gọi `and` tiếp tục.

## 4. Hợp thành bằng OR

Phép `OR` tạo một Specification mới thỏa khi ít nhất một đặc tả thành phần thỏa:

\[
(A \lor B)(x) = A(x) \lor B(x)
\]

Triển khai trong Java:

```java
default Specification<T> or(Specification<T> other) {
    Objects.requireNonNull(other, "other specification");
    return candidate ->
        this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
}
```

Toán tử `||` cũng short-circuit: nếu vế trái là `true`, vế phải không được gọi.

Ví dụ, người dùng muốn tìm sản phẩm thuộc danh mục sách **hoặc** văn phòng phẩm:

```java
Specification<Product> books = product ->
    "books".equals(product.getCategory());

Specification<Product> stationery = product ->
    "stationery".equals(product.getCategory());

Specification<Product> selectedCategories = books.or(stationery);
```

Khi ghép `AND` với `OR`, cần dùng ngoặc để làm rõ nhóm điều kiện. Ví dụ “đang hoạt động, còn hàng và thuộc sách hoặc văn phòng phẩm” có nghĩa:

```java
Specification<Product> selected = active
    .and(inStock)
    .and(books.or(stationery));
```

Tương ứng logic:

\[
Active \land InStock \land (Books \lor Stationery)
\]

Nếu viết `active.and(inStock).and(books).or(stationery)`, kết quả mang nghĩa khác:

\[
(Active \land InStock \land Books) \lor Stationery
\]

Trong cách thứ hai, mọi sản phẩm văn phòng phẩm đều được nhận kể cả khi ngừng kinh doanh hoặc hết hàng. Nhóm ngoặc là một phần của ý nghĩa truy vấn.

## 5. Hợp thành bằng NOT

Phép `NOT` đảo kết quả của một Specification:

\[
(\neg A)(x) = \neg A(x)
\]

Triển khai:

```java
default Specification<T> not() {
    return candidate -> !this.isSatisfiedBy(candidate);
}
```

Ví dụ, tìm sản phẩm không thuộc danh mục sách:

```java
Specification<Product> notBooks = books.not();
```

Hoặc tìm sản phẩm đang hoạt động nhưng chưa được gắn nhãn nổi bật:

```java
Specification<Product> activeAndNotFeatured = active
    .and(featured.not());
```

`NOT` cần được dùng cẩn thận khi dữ liệu có giá trị thiếu. Trong Java, một predicate boolean thường có hai kết quả `true` hoặc `false`; trong SQL, điều kiện có thể có thêm `UNKNOWN` do `NULL`. Vì vậy, phủ định một biểu thức Java không tự động tương đương với `NOT` trên SQL nếu quy tắc nullability khác nhau.

## 6. Một interface Specification hoàn chỉnh hơn

Có thể kết hợp ba phép toán vào một interface nhỏ:

```java
import java.util.Objects;

@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

Hợp đồng ở đây giả định `candidate` khác `null`; nếu hệ thống cho phép kiểm tra đối tượng null, cần quy định rõ hành vi ở một lớp bao hoặc trong từng Specification. Không nên để mỗi đặc tả tự xử lý null theo một cách khác nhau.

Một Specification có thể là:

- **Atomic specification:** một điều kiện nhỏ như `active`, `inStock`, `priceAtMost`.
- **Composite specification:** một biểu thức được tạo bằng cách ghép nhiều đặc tả nhỏ.
- **Business specification:** một quy tắc nghiệp vụ có tên phản ánh ngôn ngữ của miền, chẳng hạn `eligibleForDiscount` hoặc `canBePublished`.

Khi dùng nhiều lần, nên đặt tên cho các đặc tả nghiệp vụ thay vì để toàn bộ điều kiện nằm trong một chuỗi lambda dài.

## 7. Ví dụ hoàn chỉnh: xây dựng truy vấn sản phẩm

Giả sử ứng dụng có lớp `Product` với các phương thức `isActive()`, `getCategory()`, `getPrice()`, `getStock()` và `getName()`. Ta xây dựng các đặc tả nguyên tử:

```java
static Specification<Product> active() {
    return Product::isActive;
}

static Specification<Product> inCategory(String category) {
    String expected = Objects.requireNonNull(category).trim();
    return product -> expected.equalsIgnoreCase(product.getCategory());
}

static Specification<Product> priceAtMost(BigDecimal maxPrice) {
    BigDecimal limit = Objects.requireNonNull(maxPrice);
    return product -> product.getPrice() != null
        && product.getPrice().compareTo(limit) <= 0;
}

static Specification<Product> inStock() {
    return product -> product.getStock() > 0;
}

static Specification<Product> nameContains(String keyword) {
    String term = Objects.requireNonNull(keyword)
        .trim()
        .toLowerCase(Locale.ROOT);

    return product -> term.isEmpty()
        || (product.getName() != null
            && product.getName().toLowerCase(Locale.ROOT).contains(term));
}
```

Một số quyết định được thể hiện rõ trong các hàm này:

- Tham số tìm kiếm được kiểm tra và chuẩn hóa trước khi tạo Specification.
- Giá null không được xem là giá nằm trong ngân sách.
- Từ khóa rỗng có nghĩa là không lọc theo tên.
- So sánh tên không phân biệt hoa thường theo quy tắc `Locale.ROOT`.

Từ các đặc tả nhỏ, tạo truy vấn hoàn chỉnh:

```java
Specification<Product> searchSpec = active()
    .and(inCategory("books"))
    .and(priceAtMost(new BigDecimal("500000")))
    .and(inStock())
    .and(nameContains("java"));

List<Product> matches = products.stream()
    .filter(searchSpec::isSatisfiedBy)
    .collect(Collectors.toList());
```

Đọc `searchSpec` giống như đọc một câu mô tả: sản phẩm đang hoạt động, thuộc danh mục sách, giá tối đa 500.000, còn hàng và tên có chứa “java”. Cách đọc này thường dễ kiểm tra hơn một biểu thức điều kiện lớn lặp lại trong nhiều lớp.

## 8. Truy vấn có điều kiện tùy chọn

Màn hình tìm kiếm thường có nhiều trường tùy chọn: danh mục, giá tối thiểu, giá tối đa, trạng thái, từ khóa. Người dùng có thể chỉ nhập một vài trường. Ta có thể bắt đầu bằng một đặc tả trung tính luôn đúng, rồi thêm các điều kiện đã được cung cấp.

```java
Specification<Product> spec = product -> true;

if (category != null && !category.trim().isEmpty()) {
    spec = spec.and(inCategory(category));
}

if (minPrice != null) {
    spec = spec.and(product -> product.getPrice() != null
        && product.getPrice().compareTo(minPrice) >= 0);
}

if (maxPrice != null) {
    spec = spec.and(priceAtMost(maxPrice));
}

if (onlyAvailable) {
    spec = spec.and(inStock());
}
```

Đây là cách xây dựng một truy vấn từ các bộ lọc người dùng đã chọn. Đặc tả `product -> true` đóng vai trò điều kiện trung tính của phép AND: `true AND A` tương đương `A`.

Nếu giao diện cho phép chọn nhiều giá trị danh mục, có thể tạo một nhóm OR:

```java
Specification<Product> categorySpec = inCategory("books")
    .or(inCategory("stationery"));

spec = spec.and(categorySpec);
```

Nên tách nhóm điều kiện thành biến có tên khi biểu thức bắt đầu dài. Điều này giảm nhầm lẫn về ưu tiên logic và giúp kiểm thử từng nhóm riêng.

## 9. Specification trong bộ nhớ và Specification cho database

Một điểm quan trọng là **không phải mọi Specification đều có thể tự động chuyển thành SQL**. Interface `isSatisfiedBy(T)` ở trên thực thi Java code trên từng đối tượng đã được nạp vào bộ nhớ. Nếu ứng dụng tải một triệu sản phẩm rồi dùng Stream lọc, toàn bộ dữ liệu có thể đã phải đi qua mạng và được tạo thành object trước khi lọc.

Có hai cách triển khai thường gặp:

| Cách triển khai | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Predicate trong bộ nhớ | Gọi `isSatisfiedBy` trên từng object | Tập dữ liệu nhỏ, object đã có sẵn trong bộ nhớ hoặc quy tắc chỉ áp dụng ở tầng ứng dụng |
| Đặc tả có thể dịch thành query | Biểu diễn điều kiện thành cây biểu thức/Criteria để database thực thi | Dữ liệu lớn, cần tận dụng index, join, lọc và phân trang ở nguồn |

Với database, Specification thường cần mang cấu trúc có thể diễn giải, chẳng hạn một AST (abstract syntax tree), hoặc sử dụng API Criteria của ORM. Ví dụ khái niệm với JPA Criteria:

```java
// Minh họa cách một specification được chuyển thành predicate của database.
return (root, query, builder) -> builder.and(
    builder.isTrue(root.get("active")),
    builder.equal(root.get("category"), "books"),
    builder.gt(root.get("stock"), 0)
);
```

Ở đây, lambda không chạy trên từng `Product` đã nạp. Nó xây dựng biểu thức Criteria để provider dịch thành truy vấn. Một số thư viện Spring Data JPA cung cấp interface `Specification<T>` với hợp đồng tương tự. API cụ thể phụ thuộc framework và phiên bản.

Nếu cần dùng cùng một khái niệm cho cả in-memory và database, hãy thiết kế một mô hình điều kiện có cấu trúc hoặc hai adapter có chung ngữ nghĩa. Đừng giả định có thể lấy một lambda Java bất kỳ rồi dịch chính xác thành SQL: lambda có thể gọi dịch vụ, dùng trạng thái bên ngoài, gọi phương thức tùy ý hoặc chứa logic mà database không biết cách biểu diễn.

## 10. SQL tương ứng và vấn đề NULL

Đặc tả sản phẩm ở ví dụ trên có thể tương ứng với truy vấn SQL:

```sql
SELECT id, name, category, price, stock
FROM products
WHERE active = TRUE
  AND category = :category
  AND price <= :max_price
  AND stock > 0
  AND LOWER(name) LIKE :name_pattern;
```

Các tham số `:category`, `:max_price` và `:name_pattern` nên được bind parameter để tránh nối chuỗi đầu vào thành SQL. Với từ khóa `java`, giá trị `:name_pattern` thường là `%java%`; nếu người dùng có thể nhập ký tự đại diện `%` hoặc `_`, cần escape chúng theo quy tắc của database nếu muốn tìm chuỗi literal. Bind parameter vừa bảo vệ truy vấn vừa giúp database tái sử dụng kế hoạch trong những điều kiện phù hợp.

Tuy nhiên, cần chú ý khác biệt ngữ nghĩa giữa Java và SQL:

- Java `boolean` có hai giá trị `true` và `false` (không tính kiểu bọc `Boolean` có thể null).
- Điều kiện SQL có thể trả `TRUE`, `FALSE` hoặc `UNKNOWN` khi biểu thức liên quan đến `NULL`.
- `NOT UNKNOWN` vẫn là `UNKNOWN`; hàng có điều kiện `WHERE` là `UNKNOWN` sẽ bị loại.
- `price <= :max_price` không đúng khi `price` là `NULL`; truy vấn không trả hàng đó.
- `NOT (active = TRUE)` không nhất thiết giống `active = FALSE` nếu `active` cho phép `NULL`.

Do đó, nếu Specification trong bộ nhớ coi null là false, truy vấn database phải được thiết kế để tạo cùng tập kết quả. Nếu hai nơi xử lý null khác nhau, cùng một truy vấn có thể cho kết quả khác khi chạy trên collection và khi chạy trên database.

## 11. Đại số Boolean và các quy tắc hợp thành

Specification dựa trên đại số Boolean. Một số quy tắc hữu ích khi đọc và rút gọn biểu thức:

| Quy tắc | Biểu thức | Ý nghĩa |
|---|---|---|
| Giao hoán AND | `A AND B = B AND A` | Đổi thứ tự hai điều kiện không đổi kết quả logic thuần |
| Giao hoán OR | `A OR B = B OR A` | Đổi thứ tự hai nhánh OR không đổi kết quả logic thuần |
| Kết hợp AND | `(A AND B) AND C = A AND (B AND C)` | Có thể nhóm lại các điều kiện AND |
| Kết hợp OR | `(A OR B) OR C = A OR (B OR C)` | Có thể nhóm lại các điều kiện OR |
| Phân phối | `A AND (B OR C) = (A AND B) OR (A AND C)` | Có thể biến đổi cách nhóm logic |
| Phủ định kép | `NOT (NOT A) = A` | Phủ định hai lần trả lại điều kiện ban đầu |
| Đồng nhất AND | `A AND TRUE = A` | Điều kiện luôn đúng không làm thay đổi kết quả |
| Đồng nhất OR | `A OR FALSE = A` | Điều kiện luôn sai không làm thay đổi kết quả |

Các đẳng thức trên nói về kết quả logic. Nếu các predicate có tác dụng phụ, ném lỗi hoặc phụ thuộc trạng thái thay đổi, việc đổi thứ tự đánh giá có thể quan sát được. Vì vậy, Specification dùng để lọc nên ưu tiên các hàm thuần, xác định và không gây tác dụng phụ.

## 12. Specification không đồng nghĩa với một truy vấn SQL

Specification mô tả **điều kiện miền nghiệp vụ**. Query object hoặc repository query có thể mô tả **cách lấy dữ liệu** từ một nguồn cụ thể. Hai khái niệm có thể phối hợp nhưng không nên đánh đồng.

Ví dụ:

- `EligibleForDiscount` mô tả sản phẩm/khách hàng có đủ điều kiện hưởng giảm giá hay không.
- `ProductSearchQuery` có thể chứa từ khóa, trang hiện tại, kích thước trang và thứ tự sắp xếp.
- Repository chịu trách nhiệm dịch tiêu chí thành truy vấn database, thực hiện phân trang và trả dữ liệu.

Một truy vấn tìm kiếm có thể bao gồm nhiều Specification cộng với các tham số trình bày như `page`, `size`, `sort`. Không nên nhồi mọi chi tiết truy cập dữ liệu vào một Specification nếu chúng không phải điều kiện đúng/sai trên đối tượng.

## 13. Tổ chức Specification trong ứng dụng

Một số nguyên tắc tổ chức giúp đặc tả dễ duy trì:

1. **Đặt tên theo ngôn ngữ nghiệp vụ:** dùng `isPurchasable`, `isEligibleForDiscount`, `belongsToRegion` thay vì `check1`, `conditionA`.
2. **Giữ mỗi đặc tả tập trung:** một Specification nguyên tử nên biểu diễn một quy tắc rõ ràng.
3. **Đưa tham số vào lúc tạo đặc tả:** tạo `priceAtMost(limit)` thay vì đọc biến toàn cục thay đổi theo thời gian.
4. **Chuẩn hóa dữ liệu tìm kiếm:** trim chuỗi, chuẩn hóa hoa thường, kiểm tra khoảng giá và quy tắc ngày giờ trước khi hợp thành.
5. **Quy định rõ null:** xác định candidate, thuộc tính và tham số nào được phép null, và null có ý nghĩa gì.
6. **Tách quy tắc bảo mật:** tenant scope, quyền truy cập và row-level policy cần được áp dụng bắt buộc ở tầng đáng tin cậy; không phụ thuộc vào bộ lọc tùy chọn từ giao diện.
7. **Không để Specification thực hiện ghi dữ liệu:** việc kiểm tra điều kiện nên thuần túy; hành động cập nhật, gửi thông báo hoặc đặt hàng thuộc bước nghiệp vụ khác.

Với truy vấn động, có thể dùng builder để thu thập các điều kiện tùy chọn rồi hợp thành một Specification cuối. Builder quản lý tham số và cấu trúc nhóm; Specification biểu diễn logic điều kiện.

## 14. Hiệu năng và giới hạn

Khi áp dụng một Specification trong bộ nhớ, mỗi đối tượng phải được kiểm tra. Với `N` đối tượng và `K` điều kiện đơn giản, chi phí thường tỷ lệ theo số lần đánh giá, xấp xỉ `O(N × K)`. Điều kiện có thể dừng sớm qua AND/OR giúp tránh gọi một số predicate phía sau, nhưng toàn bộ danh sách vẫn phải được duyệt nếu cần tìm tất cả kết quả.

Với database, một đặc tả được dịch thành SQL có thể tận dụng index, join, partition pruning và pagination. Nhưng hiệu quả phụ thuộc cách biểu diễn điều kiện, thống kê, độ chọn lọc và kế hoạch thực thi. Ví dụ `LOWER(name) LIKE '%java%'` có thể không dùng được index B-tree thông thường nếu không có functional index hoặc chiến lược tìm kiếm phù hợp.

Một số giới hạn cần cân nhắc:

- Specification quá nhỏ và ghép quá nhiều lớp có thể khó debug nếu không có cách xem cấu trúc cuối.
- Một lambda tùy ý không thể tự động chuyển thành truy vấn database.
- Quy tắc phụ thuộc dịch vụ bên ngoài có thể làm truy vấn chậm và không thể pushdown.
- Các điều kiện OR rộng có thể làm database chọn kế hoạch kém hiệu quả.
- Phân trang phải được thực hiện ở nguồn dữ liệu trước khi tải toàn bộ kết quả, nếu không có thể sai tổng số trang và tốn bộ nhớ.
- Cache kết quả cần xét tính ổn định của tham số và dữ liệu nguồn; Specification có thể giống nhau nhưng kết quả thay đổi khi dữ liệu thay đổi.

Hãy dùng execution plan và số liệu thực tế để đánh giá thay vì mặc định rằng Specification tự làm truy vấn nhanh hơn. Mục tiêu chính của pattern là tổ chức và hợp thành quy tắc rõ ràng; tối ưu hiệu năng cần được thực hiện ở tầng thực thi phù hợp.

## 15. Kiểm thử Specification

Specification có lợi thế là có thể kiểm thử độc lập trước khi ghép vào truy vấn lớn. Với mỗi đặc tả nguyên tử, cần có đối tượng thỏa, không thỏa và trường hợp biên.

Ví dụ kiểm thử `priceAtMost`:

```java
@Test
void acceptsPriceAtLimit() {
    Product product = productWithPrice("500000");
    Specification<Product> spec = priceAtMost(new BigDecimal("500000"));

    assertTrue(spec.isSatisfiedBy(product));
}

@Test
void rejectsPriceAboveLimit() {
    Product product = productWithPrice("500001");
    Specification<Product> spec = priceAtMost(new BigDecimal("500000"));

    assertFalse(spec.isSatisfiedBy(product));
}
```

Ngoài kiểm thử từng điều kiện, cần kiểm tra hợp thành:

- `A.and(B)` đúng khi cả A và B đúng.
- `A.or(B)` đúng khi ít nhất một điều kiện đúng.
- `A.not()` đảo kết quả của A.
- Ngoặc nhóm `A.and(B.or(C))` tạo kết quả đúng với bảng chân trị dự kiến.
- Điều kiện tùy chọn không được thêm khi người dùng bỏ trống trường tương ứng.
- Dữ liệu null, giá đúng ngưỡng, giá âm, chuỗi rỗng và chữ hoa/thường được xử lý theo quy tắc đã công bố.

Nếu có hai adapter, một chạy trong bộ nhớ và một dịch sang SQL/Criteria, nên dùng cùng một bộ dữ liệu kiểm thử và so sánh tập ID trả về. Đây là cách phát hiện khác biệt ngữ nghĩa giữa Java và database, đặc biệt ở null, collation, thời gian và phép so sánh số.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Specification chỉ là một biểu thức lambda | Lambda có thể là cách cài đặt một Specification, nhưng pattern còn nhấn mạnh việc đặt tên, tái sử dụng và hợp thành quy tắc nghiệp vụ. |
| `AND`, `OR`, `NOT` chỉ là nối chuỗi điều kiện | Chúng tạo cấu trúc logic; vị trí ngoặc quyết định ý nghĩa của truy vấn. |
| Mọi Specification Java đều chuyển thành SQL được | Predicate chạy trong bộ nhớ và query expression cho database là hai cách thực thi khác nhau. |
| Lọc bằng Stream luôn tương đương lọc ở database | Khác biệt có thể xuất hiện ở `NULL`, collation, kiểu số, thời gian và dữ liệu được tải tại thời điểm khác nhau. |
| Điều kiện bảo mật có thể để người dùng bật/tắt như bộ lọc tìm kiếm | Phạm vi tenant và quyền truy cập phải được áp dụng bắt buộc ở tầng đáng tin cậy. |
| Ghép nhiều Specification luôn cải thiện hiệu năng | Pattern cải thiện cấu trúc và khả năng tái sử dụng; hiệu năng phụ thuộc engine và kế hoạch thực thi. |
| Predicate có thể ghi log hoặc gọi API tùy ý | Tác dụng phụ làm việc đổi thứ tự, short-circuit và đánh giá lặp trở nên khó dự đoán. |

## 17. Câu hỏi tự kiểm tra

Một cửa hàng muốn tìm các sản phẩm đang bán, còn hàng, có giá từ 100.000 đến 500.000 và thuộc danh mục sách hoặc văn phòng phẩm. Người dùng có thể nhập thêm từ khóa tên sản phẩm.

Hãy thiết kế các Specification nguyên tử và hợp thành truy vấn theo yêu cầu. Sau đó trả lời:

- Vì sao cần nhóm `(Books OR Stationery)` trước khi AND với điều kiện còn hàng và khoảng giá?
- Nếu từ khóa trống, đặc tả tìm theo tên nên hoạt động thế nào?
- Nếu giá sản phẩm là `null`, sản phẩm có được xem là nằm trong khoảng giá không?
- Nếu chạy predicate trên collection trong bộ nhớ, chi phí khác gì so với dịch điều kiện xuống database?
- Những khác biệt nào giữa Java và SQL cần kiểm tra để hai cách thực thi trả cùng kết quả?
- Điều kiện tenant và quyền truy cập nên được ghép ở đâu để người dùng không thể bỏ qua?

Khi biểu diễn mỗi tiêu chí tìm kiếm thành một Specification có tên và kết hợp chúng bằng AND, OR, NOT, ta tạo được truy vấn đối tượng linh hoạt mà vẫn giữ logic nghiệp vụ dễ đọc. Engine hoặc repository sau đó có thể đánh giá đặc tả trong bộ nhớ hoặc chuyển cấu trúc điều kiện sang nguồn dữ liệu thích hợp, với điều kiện ngữ nghĩa được bảo toàn.
