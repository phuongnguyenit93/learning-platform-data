# Truy vấn suy ra từ tên phương thức và giới hạn biểu đạt

Trong nhiều framework truy cập dữ liệu hướng đối tượng, người lập trình có thể khai báo truy vấn bằng tên phương thức của repository. Framework đọc tên phương thức, nhận diện thuộc tính của entity và các từ khóa như `And`, `Or`, `Between`, `Containing` hoặc `OrderBy`, rồi tạo truy vấn phù hợp với kho dữ liệu.

Cách làm này thường được gọi là *query derivation* hoặc *derived query*. Tên phương thức đóng vai trò một ngôn ngữ chuyên biệt nhỏ (*DSL*): nó mô tả điều kiện và hình dạng thao tác ở mức tên gọi, còn framework chuyển đặc tả đó thành truy vấn mà engine dữ liệu có thể thực thi.

Ví dụ với Spring Data:

```java
public interface UserRepository extends JpaRepository<User, Long> {
    List<User> findByStatusAndAgeGreaterThanOrderByCreatedAtDesc(
        UserStatus status,
        int age
    );
}
```

Tên phương thức mô tả yêu cầu tìm người dùng theo `status`, có `age` lớn hơn tham số, rồi sắp xếp theo `createdAt` giảm dần. Người viết không phải tự ghép chuỗi SQL hoặc JPQL cho trường hợp đơn giản này.

Tuy nhiên, tên phương thức chỉ có thể biểu đạt những cấu trúc mà framework định nghĩa. Khi điều kiện trở nên phức tạp, tên dài và khó đọc, hoặc truy vấn cần kiểm soát chi tiết cách lấy dữ liệu, ta cần một hình thức đặc tả rõ ràng hơn như `@Query`, Criteria API, Specification, Querydsl hoặc SQL/JPQL tường minh.

## 1. Tên phương thức là một DSL

Một phương thức repository dẫn xuất thường có hai phần:

- **Phần chủ đề (*subject*):** cho biết loại thao tác như tìm, đếm, kiểm tra tồn tại hoặc xóa; có thể có các từ khóa giới hạn kết quả như `Distinct`, `First` hay `Top`.
- **Phần vị từ (*predicate*):** thường bắt đầu sau `By`, mô tả thuộc tính cần so sánh, toán tử và cách kết hợp điều kiện.

Ví dụ:

```java
List<User> findByEmail(String email);
```

`find` cho biết đây là truy vấn tìm kiếm; `ByEmail` nói rằng điều kiện được đặt trên thuộc tính `email`. Tham số `email` được gắn vào điều kiện tương ứng theo cơ chế binding của framework.

Tên phương thức không phải câu SQL được thực thi nguyên văn. Framework phân tích tên, đối chiếu thuộc tính với mô hình entity và xây dựng truy vấn theo module lưu trữ đang dùng. Với Spring Data JPA, truy vấn dẫn xuất thường được chuyển thành JPQL rồi được JPA provider dịch tiếp thành SQL phù hợp với hệ quản trị cơ sở dữ liệu.

### 1.1. Các tiền tố thường gặp

Với repository Spring Data, các tiền tố phổ biến gồm:

| Tiền tố | Ý nghĩa thường dùng | Ví dụ |
| --- | --- | --- |
| `findBy`, `readBy`, `getBy`, `queryBy` | Tìm và trả về dữ liệu phù hợp | `findByStatus(status)` |
| `countBy` | Đếm số bản ghi phù hợp | `countByStatus(status)` |
| `existsBy` | Kiểm tra có bản ghi phù hợp hay không | `existsByEmail(email)` |
| `deleteBy`, `removeBy` | Xóa các bản ghi phù hợp theo ngữ nghĩa module | `deleteByExpiredTrue()` |

Các tiền tố và khả năng hỗ trợ cụ thể phụ thuộc module Spring Data và phiên bản. Khi dùng framework khác, không nên mặc định rằng cùng một từ khóa có cùng ngữ nghĩa.

### 1.2. Phần `By` phân tách chủ đề và điều kiện

```java
List<User> findDistinctByStatus(UserStatus status);
List<User> findTop10ByStatusOrderByCreatedAtDesc(UserStatus status);
```

`Distinct` yêu cầu kết quả phân biệt theo quy tắc của truy vấn. `Top10` giới hạn tối đa mười kết quả. `OrderByCreatedAtDesc` chỉ định thứ tự theo thuộc tính `createdAt` giảm dần.

Các từ khóa này là thành phần cú pháp của DSL. Chúng có ý nghĩa vì parser của framework nhận diện chúng; viết một từ tiếng Anh có vẻ hợp lý vào tên phương thức không có nghĩa framework sẽ hiểu nó như một điều kiện tùy ý.

## 2. Điều kiện được biểu đạt bằng tên phương thức

Framework thường hỗ trợ một tập toán tử cho các kiểu thuộc tính phổ biến. Ví dụ dưới đây minh họa cú pháp của Spring Data; cần đối chiếu tài liệu của module và phiên bản đang sử dụng.

### 2.1. So sánh bằng và khác

```java
List<User> findByStatus(UserStatus status);
List<User> findByStatusNot(UserStatus status);
```

Phương thức thứ nhất tìm theo giá trị bằng; phương thức thứ hai dùng toán tử phủ định theo ngữ nghĩa truy vấn của module. Với dữ liệu có `NULL`, cần kiểm tra cách module xử lý giá trị thiếu và tham số `null`; không nên suy diễn rằng `Not` luôn tương đương với một phép so sánh hai giá trị thông thường.

### 2.2. So sánh số và khoảng giá trị

```java
List<User> findByAgeGreaterThan(int age);
List<User> findByAgeGreaterThanEqual(int age);
List<User> findByAgeLessThan(int age);
List<User> findByAgeBetween(int min, int max);
```

Các từ khóa thường gặp gồm `GreaterThan`, `GreaterThanEqual`, `LessThan`, `LessThanEqual`, `Between` và `Before`/`After` với kiểu thời gian phù hợp.

Tên phương thức giúp người đọc nhận ra phép so sánh, nhưng ý nghĩa vẫn phụ thuộc kiểu thuộc tính, kiểu tham số và cách framework ánh xạ chúng. Ví dụ, so sánh ngày giờ cần chú ý múi giờ, độ chính xác và kiểu thời gian được lưu.

### 2.3. Chuỗi và tìm kiếm một phần

```java
List<User> findByNameStartingWith(String prefix);
List<User> findByNameEndingWith(String suffix);
List<User> findByNameContaining(String fragment);
List<User> findByNameContainingIgnoreCase(String fragment);
List<User> findByNameLike(String pattern);
```

Các toán tử `StartingWith`, `EndingWith`, `Containing` và `Like` thường được dùng để tạo điều kiện tìm chuỗi. `IgnoreCase` yêu cầu so sánh không phân biệt chữ hoa/chữ thường trong trường hợp module hỗ trợ thuộc tính đó.

Đừng coi các từ khóa tìm kiếm chuỗi là một bộ máy tìm kiếm toàn văn. `Containing` thường tương ứng với phép so khớp chuỗi kiểu `LIKE` trong JPA; nó không tự cung cấp xếp hạng mức độ liên quan, phân tích ngôn ngữ, stemming hoặc tìm kiếm gần đúng. Nếu yêu cầu là tìm kiếm toàn văn, cần dùng khả năng chuyên biệt của database hoặc search engine.

### 2.4. NULL, boolean và tập giá trị

```java
List<User> findByDeletedAtIsNull();
List<User> findByDeletedAtIsNotNull();
List<User> findByEnabledTrue();
List<User> findByEnabledFalse();
List<User> findByStatusIn(Collection<UserStatus> statuses);
List<User> findByStatusNotIn(Collection<UserStatus> statuses);
```

Các từ khóa như `IsNull`, `IsNotNull`, `True`, `False`, `In` và `NotIn` giúp biểu đạt điều kiện thường gặp. Với tập rỗng, giá trị `null` hoặc phần tử `null` trong collection, hành vi có thể phụ thuộc framework và database; hãy xác định rõ đầu vào được phép và kiểm thử trường hợp biên.

### 2.5. Kết hợp điều kiện

```java
List<User> findByStatusAndAgeGreaterThan(
    UserStatus status,
    int age
);

List<User> findByEmailOrPhone(String email, String phone);
```

`And` kết hợp điều kiện; `Or` biểu đạt lựa chọn giữa các điều kiện. Với một số parser như Spring Data, cấu trúc được phân tích theo các nhóm `Or` chứa các phần `And`, nên `And` có mức kết hợp chặt hơn trong cấu trúc được tạo. Dù vậy, tên phương thức không cung cấp cú pháp ngoặc tùy ý để biểu diễn mọi biểu thức logic.

Khi yêu cầu cần nhóm điều kiện phức tạp, chẳng hạn `(A OR B) AND (C OR D)`, đừng cố nhồi toàn bộ biểu thức vào một tên phương thức. Dùng truy vấn tường minh hoặc API xây dựng predicate để thể hiện dấu ngoặc và ý nghĩa chính xác.

## 3. Truy vấn theo thuộc tính lồng nhau

Trong mô hình hướng đối tượng, một entity có thể tham chiếu entity khác. Derived query thường cho phép đi theo đường dẫn thuộc tính để tạo điều kiện trên thuộc tính lồng nhau.

Giả sử `User` có thuộc tính `address`, và `Address` có thuộc tính `city`:

```java
List<User> findByAddressCity(String city);
```

Framework có thể phân tích `AddressCity` thành đường dẫn `address.city`. Khi tên thuộc tính có thể gây nhập nhằng, dấu gạch dưới có thể được dùng để đánh dấu ranh giới đường dẫn:

```java
List<User> findByAddress_City(String city);
```

Đường dẫn thuộc tính dựa trên tên thuộc tính Java trong mô hình entity, không nhất thiết là tên cột trong database. Ví dụ, thuộc tính `createdAt` có thể được ánh xạ tới cột `created_at`; tên method vẫn dùng `CreatedAt`.

### 3.1. Đường dẫn thuộc tính có thể tạo phép nối

Khi truy vấn thuộc tính của quan hệ, JPA provider có thể cần tạo phép nối để truy cập dữ liệu liên quan. Vì vậy, một method trông ngắn không có nghĩa truy vấn SQL tạo ra cũng đơn giản.

Ví dụ:

```java
List<Order> findByCustomer_Address_City(String city);
```

Tên phương thức mô tả đường dẫn `order.customer.address.city`. Framework và provider quyết định cách biểu diễn quan hệ đó trong truy vấn. Nếu cần kiểm soát chính xác loại join, điều kiện `ON`, chiến lược fetch hoặc hình dạng kết quả, derived query có thể không đủ.

### 3.2. Tránh tên thuộc tính nhập nhằng

Nếu entity có các thuộc tính mà tên ghép có thể được phân tích theo nhiều cách, parser có thể chọn đường dẫn không như người viết dự định hoặc báo lỗi khi khởi tạo repository. Dùng dấu phân cách rõ ràng, đặt tên thuộc tính nhất quán và kiểm tra lỗi tạo repository giúp phát hiện vấn đề sớm.

## 4. Giới hạn kết quả, sắp xếp và phân trang

Derived query có thể biểu đạt một số yêu cầu về số lượng và thứ tự.

### 4.1. First và Top

```java
Optional<User> findFirstByStatusOrderByCreatedAtDesc(UserStatus status);

List<User> findTop20ByStatusOrderByCreatedAtDesc(UserStatus status);
```

`First` và `Top` giới hạn số kết quả. Khi cần kết quả ổn định, hãy nêu `OrderBy` với tiêu chí đủ phân biệt. Nếu nhiều bản ghi có cùng `createdAt`, có thể thêm khóa duy nhất làm tiêu chí phụ:

```java
List<User> findTop20ByStatusOrderByCreatedAtDescIdDesc(UserStatus status);
```

Không nên giả định “bản ghi đầu tiên” có ý nghĩa cố định nếu không có thứ tự được quy định.

### 4.2. Sort và Pageable

Với Spring Data, có thể nhận tham số `Sort` hoặc `Pageable` để điều khiển thứ tự và phân trang tại thời điểm gọi:

```java
Page<User> findByStatus(UserStatus status, Pageable pageable);

List<User> findByStatus(UserStatus status, Sort sort);
```

`Page` thường cung cấp thông tin tổng số phần tử hoặc tổng số trang; để có thông tin này, framework có thể cần thực hiện thêm truy vấn đếm. `Slice` chỉ cho biết còn trang tiếp theo hay không và có thể tránh chi phí đếm tổng trong một số trường hợp.

Phân trang cần một thứ tự ổn định nếu dữ liệu có thể thay đổi giữa các lần lấy trang. Nếu chỉ sắp xếp theo cột không duy nhất, các dòng có cùng giá trị có thể đổi vị trí giữa các lần truy vấn. Thêm khóa phụ duy nhất giúp thứ tự xác định hơn, nhưng không thay thế cơ chế snapshot nếu ứng dụng yêu cầu tính nhất quán xuyên nhiều trang.

## 5. Các loại kết quả và hợp đồng của phương thức

Tên phương thức mô tả điều kiện, còn kiểu trả về xác định cách ứng dụng nhận kết quả.

```java
List<User> findByStatus(UserStatus status);
Optional<User> findByEmail(String email);
boolean existsByEmail(String email);
long countByStatus(UserStatus status);
Page<User> findByEnabledTrue(Pageable pageable);
```

Một số lưu ý:

- `List<T>` phù hợp khi cần lấy tập kết quả và kích thước vừa phải.
- `Optional<T>` thể hiện trường hợp không có kết quả hoặc yêu cầu một kết quả theo hợp đồng của phương thức. Nếu có nhiều kết quả trong khi phương thức đòi một kết quả, framework có thể báo lỗi không duy nhất.
- `existsBy...` biểu đạt câu hỏi có ít nhất một bản ghi phù hợp.
- `countBy...` trả số lượng bản ghi phù hợp.
- `Page<T>` và `Slice<T>` hỗ trợ phân trang theo API của Spring Data.
- Một số module hỗ trợ `Stream<T>` hoặc projection; cần đọc hợp đồng về transaction, tài nguyên và vòng đời kết quả.

Kiểu trả về không làm thay đổi điều kiện lọc, nhưng có thể làm thay đổi cách framework thực hiện truy vấn, số truy vấn phát sinh và lượng dữ liệu được tải.

## 6. Khi tên phương thức trở nên khó đọc

Derived query có lợi thế khi phương thức ngắn và thể hiện một quy tắc nghiệp vụ quen thuộc. Khi điều kiện tăng lên, tên có thể trở thành một câu dài khó phân tích.

```java
List<Order> findByStatusAndPaymentMethodAndCustomer_RegionAndCreatedAtBetweenAndTotalGreaterThanOrderByCreatedAtDesc(
    OrderStatus status,
    PaymentMethod paymentMethod,
    String region,
    Instant from,
    Instant to,
    BigDecimal minimumTotal
);
```

Phương thức này vẫn có thể hợp lệ, nhưng người đọc phải giải mã nhiều thuộc tính, toán tử và thứ tự. Nếu tên cần xuống nhiều dòng hoặc người review phải đếm từng `And` để hiểu logic, đó là dấu hiệu DSL đã vượt quá mức dễ đọc.

Một tiêu chí thực tế: tên phương thức nên giúp người đọc hiểu ngay điều kiện nghiệp vụ mà không cần tra lại parser. Nếu không, hãy chuyển phần đặc tả sang một hình thức có cấu trúc rõ hơn.

## 7. Những giới hạn biểu đạt quan trọng

Derived query không phải ngôn ngữ truy vấn tổng quát. Nó được thiết kế để bao phủ các mẫu phổ biến bằng một tập từ khóa có giới hạn.

### 7.1. Không diễn đạt mọi biểu thức logic tùy ý

Tên phương thức có thể kết hợp các điều kiện theo grammar cố định, nhưng không thuận tiện để thể hiện nhóm ngoặc phức tạp, biểu thức điều kiện lồng nhiều cấp hoặc logic có thể bật/tắt tùy tham số.

Nếu truy vấn cần `(status = PAID OR status = SHIPPED) AND (region = A OR region = B)`, một tên method dài dễ gây hiểu nhầm. Dùng `@Query`, Specification hoặc Criteria API để thể hiện nhóm điều kiện rõ ràng hơn.

### 7.2. Khó biểu đạt phép tổng hợp và nhóm

Tên method có thể hỗ trợ `countBy` hoặc `existsBy`, nhưng điều đó không đồng nghĩa nó biểu đạt được mọi phép tổng hợp. Các yêu cầu như `GROUP BY`, `HAVING`, nhiều hàm tổng hợp, nhóm theo nhiều khóa hoặc trả về cấu trúc báo cáo thường cần truy vấn tường minh hoặc projection thích hợp.

### 7.3. Khó kiểm soát projection và hình dạng dữ liệu phức tạp

Nếu chỉ cần một số cột, một DTO tùy chỉnh, phép tính trong danh sách kết quả hoặc cấu trúc lồng nhau, derived query đơn thuần có thể không đủ rõ. Spring Data có projection và constructor expression trong các hình thức truy vấn khác; cần chọn API phù hợp với hình dạng đầu ra.

### 7.4. Không kiểm soát chi tiết JOIN và fetch plan

Đường dẫn thuộc tính có thể khiến framework tạo join cần thiết để lọc, nhưng không nhất thiết cho phép chỉ định mọi chi tiết của `JOIN ... ON`, fetch join hoặc thứ tự tải quan hệ. Nếu cần tránh N+1, kiểm soát dữ liệu liên quan được tải hoặc định nghĩa điều kiện nối đặc biệt, hãy xem xét `@EntityGraph` hoặc truy vấn tường minh.

### 7.5. Không diễn đạt tự nhiên truy vấn con, CTE và tính năng riêng của database

Các yêu cầu như subquery phức tạp, common table expression (CTE), window function, recursive query, full-text search hoặc hàm riêng của database thường vượt ngoài grammar tên phương thức. Dùng JPQL, Criteria/Querydsl hoặc native SQL theo nhu cầu.

### 7.6. Khó kiểm soát kế hoạch thực thi và hiệu năng

Tên method ngắn không bảo đảm truy vấn sinh ra hiệu quả. Truy vấn theo thuộc tính lồng nhau có thể tạo join; `Page` có thể phát sinh truy vấn đếm; tải entity có thể kéo theo truy vấn bổ sung khi truy cập quan hệ lazy. Cần xem SQL được sinh, số lần truy cập database và execution plan khi hiệu năng quan trọng.

## 8. Chọn công cụ nào khi derived query không đủ?

Spring Data cung cấp nhiều cách khai báo truy vấn. Chọn công cụ dựa trên độ phức tạp, khả năng tái sử dụng và mức kiểm soát cần có.

| Cách viết | Phù hợp khi | Đặc điểm |
| --- | --- | --- |
| Derived query | Điều kiện ngắn, phổ biến, dựa trên thuộc tính entity | Tên method là DSL; ít mã phụ trợ. |
| `@Query` với JPQL | Cần join, projection, nhóm hoặc biểu thức rõ ràng | Truy vấn khai báo trực tiếp trên mô hình entity. |
| Native SQL | Cần tính năng riêng của database, CTE hoặc SQL cụ thể | Kiểm soát SQL cao hơn, đổi lại phụ thuộc hệ quản trị và schema. |
| Criteria API | Cần xây dựng truy vấn động bằng API có kiểu | Cấu trúc truy vấn được tạo bằng đối tượng; mã có thể dài. |
| Specification | Cần ghép các predicate động và tái sử dụng điều kiện | Tốt cho bộ lọc tùy chọn và điều kiện có thể kết hợp. |
| Querydsl | Cần truy vấn động có hỗ trợ kiểu và biểu thức phong phú | Biểu đạt cấu trúc truy vấn bằng API chuyên biệt. |

### 8.1. Dùng `@Query` khi muốn nêu rõ JPQL

```java
@Query("""
    select u
    from User u
    where (u.status = :activeStatus or u.status = :pendingStatus)
      and u.createdAt >= :from
    order by u.createdAt desc
    """)
List<User> findRecentActiveOrPending(
    @Param("activeStatus") UserStatus activeStatus,
    @Param("pendingStatus") UserStatus pendingStatus,
    @Param("from") Instant from
);
```

JPQL cho phép viết dấu ngoặc và cấu trúc logic trực tiếp. Tên phương thức lúc này có thể đặt theo ý nghĩa nghiệp vụ, còn truy vấn nằm trong annotation. Hãy dùng tham số binding thay vì nối trực tiếp dữ liệu người dùng vào chuỗi truy vấn.

### 8.2. Dùng Specification cho bộ lọc tùy chọn

Giả sử màn hình tìm kiếm cho phép người dùng nhập trạng thái, khu vực và khoảng thời gian; mỗi điều kiện có thể vắng mặt. Specification cho phép xây dựng từng predicate độc lập rồi kết hợp khi có giá trị:

```java
Specification<Order> spec = (root, query, cb) -> cb.conjunction();

if (status != null) {
    spec = spec.and((root, query, cb) ->
        cb.equal(root.get("status"), status));
}

if (region != null && !region.isBlank()) {
    spec = spec.and((root, query, cb) ->
        cb.equal(root.get("customer").get("region"), region));
}

if (from != null) {
    spec = spec.and((root, query, cb) ->
        cb.greaterThanOrEqualTo(root.get("createdAt"), from));
}
```

Đây là ví dụ khái niệm; phần import, kiểu generic và cách khởi tạo Specification cụ thể phụ thuộc phiên bản Spring Data JPA. Ưu điểm là các điều kiện tùy chọn được ghép theo cấu trúc, không cần tạo hàng loạt tên phương thức cho mọi tổ hợp tham số.

## 9. Ngữ nghĩa và hiệu năng vẫn cần được kiểm chứng

Derived query làm giảm lượng mã truy vấn viết tay, nhưng không loại bỏ trách nhiệm hiểu ngữ nghĩa.

### 9.1. Xác nhận parser hiểu đúng tên phương thức

Kiểm tra tên thuộc tính, kiểu tham số, toán tử và đường dẫn lồng nhau. Repository có thể lỗi ngay khi khởi tạo nếu parser không tìm được thuộc tính hoặc không nhận diện được từ khóa.

### 9.2. Kiểm thử dữ liệu biên

Với từng điều kiện, nên kiểm tra:

- Không có bản ghi phù hợp và có đúng một bản ghi.
- Có nhiều bản ghi phù hợp khi phương thức trả `Optional` hoặc một kết quả đơn.
- Giá trị thuộc tính là `NULL`.
- Tham số `null`, collection rỗng hoặc khoảng thời gian đảo ngược.
- Chuỗi có chữ hoa/thường, ký tự đặc biệt hoặc wildcard.
- Thuộc tính quan hệ không có đối tượng liên quan.
- Nhiều bản ghi có cùng giá trị sắp xếp khi dùng `Top`, `First` hoặc phân trang.

Các trường hợp này làm rõ hợp đồng thực tế giữa tên method, framework, provider và database.

### 9.3. Kiểm tra SQL và số lần truy vấn

Trong môi trường kiểm thử hoặc phát triển, bật log SQL hoặc dùng công cụ quan sát để xác nhận truy vấn được sinh đúng. Kiểm tra thêm:

- Truy vấn có tạo join ngoài dự kiến không?
- `Page` có phát sinh count query và chi phí có chấp nhận được không?
- Việc truy cập quan hệ có tạo N+1 query không?
- Cột lọc và cột sắp xếp có chỉ mục phù hợp không?
- Có tải toàn bộ entity khi chỉ cần một vài cột không?

Khi cần, dùng `EXPLAIN` của hệ quản trị để xem kế hoạch thực thi. Không đánh giá hiệu năng chỉ dựa vào độ dài tên phương thức.

### 9.4. Kiểm thử hợp đồng thay vì chi tiết triển khai

Nếu method chỉ cam kết trả về các entity thỏa điều kiện, kiểm thử nên xác nhận đúng tập kết quả và thứ tự nếu thứ tự được yêu cầu. Tránh phụ thuộc vào alias, cách đặt tên bảng hoặc một chi tiết SQL nội bộ không thuộc hợp đồng của ứng dụng.

## 10. Quy tắc đặt tên method dễ hiểu

- Dùng tên thuộc tính đúng theo mô hình entity, không dùng tên cột vật lý trừ khi đó cũng là tên thuộc tính.
- Giữ một method tập trung vào một ý nghĩa truy vấn rõ ràng.
- Dùng `OrderBy` khi thứ tự là một phần của hợp đồng; thêm khóa phụ nếu cần thứ tự ổn định.
- Dùng `Top`/`First` khi giới hạn kết quả thực sự thuộc yêu cầu nghiệp vụ.
- Dùng `existsBy` nếu chỉ cần biết có hay không, thay vì tải toàn bộ entity.
- Dùng `countBy` nếu chỉ cần số lượng.
- Dùng dấu phân cách đường dẫn khi tên thuộc tính lồng nhau có thể nhập nhằng.
- Chuyển sang truy vấn tường minh khi tên trở nên quá dài hoặc logic cần nhóm ngoặc rõ ràng.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác hơn |
| --- | --- |
| Tên method chính là SQL được chạy. | Framework phân tích tên và tạo truy vấn theo module lưu trữ; JPA provider còn có thể dịch JPQL thành SQL. |
| Có thể viết bất kỳ từ tiếng Anh nào sau `By`. | Chỉ các từ khóa và cấu trúc mà parser hỗ trợ mới có ý nghĩa. |
| Tên method càng dài càng diễn đạt chính xác. | Tên quá dài dễ che khuất nhóm điều kiện và khó review. |
| `findFirst` luôn trả về cùng một bản ghi. | Cần quy định thứ tự nếu muốn xác định bản ghi đầu tiên. |
| Truy vấn thuộc tính lồng nhau không tạo JOIN. | Framework/provider có thể cần join để truy cập quan hệ. |
| Derived query luôn nhanh vì ít mã. | Hiệu năng phụ thuộc SQL sinh ra, chỉ mục, dữ liệu, fetch plan và số lần truy vấn. |
| `countBy` có thể thay thế mọi truy vấn GROUP BY. | Nó đếm số bản ghi phù hợp; không biểu đạt mọi phép nhóm và tổng hợp. |
| `null` luôn được xử lý như giá trị thông thường. | Ngữ nghĩa `NULL` và tham số `null` phụ thuộc toán tử và module; cần kiểm thử rõ. |

## 12. Quy trình quyết định có nên dùng derived query

Khi định nghĩa một phương thức repository, hãy tự hỏi:

1. Điều kiện có dựa trên một số ít thuộc tính entity và toán tử chuẩn không?
2. Tên phương thức có thể diễn đạt yêu cầu mà vẫn đọc được ngay không?
3. Có cần nhóm ngoặc logic tùy ý, truy vấn con, nhóm dữ liệu hoặc hàm đặc thù không?
4. Có cần kiểm soát projection, fetch plan hoặc phép nối chi tiết không?
5. Có nhiều điều kiện tùy chọn cần ghép động không?
6. Kiểu trả về có phù hợp với số lượng dữ liệu và yêu cầu phân trang không?
7. Đã kiểm tra SQL sinh ra, số lần truy vấn và trường hợp biên chưa?

Nếu câu trả lời chủ yếu là điều kiện đơn giản, ổn định và tên method dễ hiểu, derived query là lựa chọn phù hợp. Nếu truy vấn cần nhiều cấu trúc mà tên method không thể diễn đạt rõ, hãy dùng JPQL, Criteria, Specification, Querydsl hoặc SQL tường minh.

## Kết luận

Truy vấn suy ra từ tên phương thức là một DSL giúp chuyển các quy tắc tìm kiếm phổ biến thành tên method repository. Nó giảm mã truy vấn viết tay và giữ điều kiện gần với mô hình entity. Đổi lại, người viết phải hiểu grammar của parser, tên thuộc tính, ngữ nghĩa toán tử, cách kết hợp điều kiện và giới hạn của hình thức biểu đạt này.

Hãy dùng derived query cho điều kiện ngắn, quen thuộc và dễ đọc. Khi cần nhóm logic phức tạp, tổng hợp, projection đặc biệt, kiểm soát join/fetch hoặc truy vấn phụ thuộc database, chuyển sang hình thức đặc tả tường minh hơn. Dù dùng cách nào, vẫn cần kiểm thử kết quả, kiểm tra SQL sinh ra và đánh giá kế hoạch thực thi để bảo đảm truy vấn đúng cả về nghiệp vụ lẫn vận hành.
