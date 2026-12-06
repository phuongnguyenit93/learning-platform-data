# Ràng buộc tham số theo vị trí và theo tên với @Param

Một truy vấn repository thường có phần cấu trúc cố định và các giá trị thay đổi theo mỗi lần gọi. Ràng buộc tham số, hay parameter binding, nối giá trị của method Java với placeholder trong JPQL/SQL mà không cần ghép giá trị vào chuỗi truy vấn.

Trong Spring Data JPA, hai cách phổ biến là tham số vị trí như `?1`, `?2` và tham số có tên như `:categoryId`. `@Param` giúp khai báo rõ tên dùng để bind một method parameter.

Bài học giải thích cú pháp, khả năng refactor, tham số đặc biệt và các tình huống dễ sai với null, collection và LIKE. Ví dụ dùng JPQL cùng Java 17 trở lên; những ví dụ native SQL được phân biệt rõ với JPQL.

## 1. Phân biệt cấu trúc truy vấn và giá trị đầu vào

Ví dụ:

```jpql
select c
from Course c
where c.categoryId = :categoryId
  and c.price <= :maximumPrice
```

Ở đây:

- `Course`, `categoryId` và `price` là entity/property trong JPQL.
- `:categoryId` và `:maximumPrice` là các giá trị cần bind.
- Mỗi lần gọi có thể truyền một category và mức giá khác nhau mà giữ cấu trúc truy vấn.

Tham số không thay cho tên entity, tên bảng, tên cột hoặc một đoạn cú pháp tùy ý. Không bind chuỗi `"price desc"` rồi kỳ vọng nó trở thành mệnh đề sắp xếp.

Binding giúp giữ giá trị ở vị trí dữ liệu. Nếu người dùng tìm một tiêu đề có dấu nháy đơn, nó vẫn được xử lý như một giá trị chuỗi thay vì cần tự nối và tự escape toàn bộ câu JPQL.

## 2. Tham số theo vị trí: bắt đầu từ 1

Ví dụ repository:

```java
@Query("""
        select c
        from Course c
        where c.categoryId = ?1
          and c.price between ?2 and ?3
        order by c.id
        """)
List<Course> findInRangeByPosition(
        Long categoryId,
        BigDecimal minimumPrice,
        BigDecimal maximumPrice);
```

Ánh xạ:

| Placeholder | Method parameter |
|---|---|
| `?1` | `categoryId` |
| `?2` | `minimumPrice` |
| `?3` | `maximumPrice` |

JPQL đánh số tham số từ `1`, không phải `0`. Một placeholder có thể xuất hiện nhiều lần và thứ tự nó xuất hiện trong câu truy vấn không bắt buộc phải tăng dần. [Quy tắc input parameters của Jakarta Persistence](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Ví dụ `?1` có thể được dùng ở hai điều kiện mà chỉ có một argument tương ứng. Không thêm một method parameter thứ hai chỉ vì cùng placeholder xuất hiện lần nữa.

### Rủi ro khi đổi thứ tự

Nếu đổi signature thành:

```java
List<Course> findInRangeByPosition(
        Long categoryId,
        BigDecimal maximumPrice,
        BigDecimal minimumPrice);
```

nhưng không sửa query, khoảng giá bị đảo. Hai tham số đều `BigDecimal`, nên compiler không phát hiện lỗi ý nghĩa. Truy vấn có thể chạy nhưng không trả các hàng mong muốn.

Tham số vị trí phù hợp cho query ngắn, ít giá trị và hợp đồng thứ tự rõ. Khi method nhiều tham số hoặc hay thay đổi, tên tường minh thường dễ kiểm tra hơn.

## 3. Tham số theo tên và @Param

Ví dụ cùng nghiệp vụ, nhưng thứ tự method khác thứ tự placeholder:

```java
@Query("""
        select c
        from Course c
        where c.categoryId = :categoryId
          and c.price between :minimumPrice and :maximumPrice
        order by c.id
        """)
List<Course> findInRangeByName(
        @Param("maximumPrice") BigDecimal maximumPrice,
        @Param("categoryId") Long categoryId,
        @Param("minimumPrice") BigDecimal minimumPrice);
```

Import đúng:

```java
import org.springframework.data.repository.query.Param;
```

Đây là annotation của Spring Data, không phải một annotation có tên tương tự trong một thư viện khác.

Các quy tắc cần giữ:

- Trong query có dấu hai chấm: `:maximumPrice`.
- Trong annotation không có dấu hai chấm: `@Param("maximumPrice")`.
- Tên phải khớp chính xác, kể cả chữ hoa/chữ thường.
- Một tên trong query có thể được dùng lại nhiều lần.
- Không trộn named và positional parameter trong cùng một query JPQL.

Spring Data JPA mô tả `@Param` như cách bind tên cụ thể và giảm lỗi khi refactor thứ tự method parameters. [Named parameters trong Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

Đổi tên biến Java từ `maximumPrice` thành `priceCeiling` vẫn có thể giữ hợp đồng binding nếu annotation tiếp tục là `@Param("maximumPrice")`. Đổi tên placeholder thì phải cập nhật annotation tương ứng.

## 4. Khi nào có thể bỏ @Param?

Spring hỗ trợ tìm tên method parameter từ metadata được compiler giữ lại với cờ `-parameters`. Khi hạ tầng và bản build đã được cấu hình đúng, có thể bind theo tên Java mà không viết `@Param` cho mỗi argument.

Ví dụ cấu hình Gradle cho Java:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

Khi đó một query `:categoryId` có thể dùng parameter Java tên `categoryId` theo khả năng của phiên bản đang chạy.

Tuy nhiên, không giả định build local, CI và artifact phát hành đều giữ cùng metadata nếu chưa kiểm tra. Debug symbols không nên được coi là một sự thay thế ngầm chắc chắn cho cấu hình parameter-name discovery.

Dùng `@Param` tường minh có các lợi ích:

- Thấy hợp đồng query ngay cạnh method parameter.
- Ít phụ thuộc tên biến Java khi refactor.
- Dễ đối chiếu trong review với một query dài.

Bỏ `@Param` có thể giảm lặp lại nếu dự án đã chuẩn hóa build và quy ước. Chọn một cách nhất quán; không trộn ngẫu nhiên các kiểu chỉ vì một ví dụ ngắn có thể chạy trên máy phát triển.

## 5. Entity tối thiểu để hiểu các query

```java
package com.example.catalog;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "course_catalog")
public class Course {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "category_id", nullable = false)
    private Long categoryId;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    protected Course() {
    }

    public Course(String title, Long categoryId, BigDecimal price) {
        this.title = title;
        this.categoryId = categoryId;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

Ví dụ dùng một category ID scalar để tập trung vào binding, không mô tả quan hệ category đầy đủ. Mapping/validation nghiệp vụ có thể được mở rộng theo mô hình thực tế.

Trong JPQL, dùng `Course` và `c.categoryId`. Trong native SQL mới dùng `course_catalog` và `category_id`.

## 6. Repository minh họa hoàn chỉnh

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
            select c from Course c
            where c.categoryId = ?1
              and c.price between ?2 and ?3
            order by c.id
            """)
    List<Course> findInRangeByPosition(
            Long categoryId, BigDecimal minimumPrice, BigDecimal maximumPrice);

    @Query("""
            select c from Course c
            where c.categoryId = :categoryId
              and c.price between :minimumPrice and :maximumPrice
            order by c.id
            """)
    List<Course> findInRangeByName(
            @Param("maximumPrice") BigDecimal maximumPrice,
            @Param("categoryId") Long categoryId,
            @Param("minimumPrice") BigDecimal minimumPrice);

    @Query("select c from Course c where c.title = :title")
    List<Course> findByExactTitle(@Param("title") String title);

    @Query("""
            select c from Course c
            where c.categoryId = :categoryId
              and (:maximumPrice is null or c.price <= :maximumPrice)
            order by c.id
            """)
    List<Course> findWithOptionalMaximum(
            @Param("categoryId") Long categoryId,
            @Param("maximumPrice") BigDecimal maximumPrice);

    @Query("""
            select c from Course c
            where c.categoryId in :categoryIds
            order by c.id
            """)
    List<Course> findForCategories(
            @Param("categoryIds") Collection<Long> categoryIds);

    @Query("""
            select c from Course c
            where c.title like :pattern escape '!'
            order by c.id
            """)
    List<Course> findByTitlePattern(@Param("pattern") String pattern);
}
```

Các method có cùng return type không có nghĩa cùng ngữ nghĩa null hoặc collection rỗng. Phần tiếp theo xác định hợp đồng cho từng kiểu tham số.

## 7. Binding không tự validate nghiệp vụ

Một query đúng cú pháp vẫn có thể nhận:

```text
minimumPrice = 300
maximumPrice = 100
```

Binding đưa giá trị vào đúng chỗ, nhưng không biết người gọi đã đảo min/max ngoài ý định. Với `between`, kết quả có thể rỗng thay vì một exception dễ nhận biết.

Các kiểm tra như:

- Category bắt buộc.
- Giá không âm.
- Minimum không lớn hơn maximum.
- Độ dài chuỗi tìm kiếm được giới hạn.
- Số phần tử của collection nằm trong mức cho phép.

thuộc hợp đồng đầu vào/service/validation theo thiết kế. `@Param` không thay thế chúng.

Tương tự, typed parameter như `BigDecimal` giúp ý định Java rõ hơn, nhưng SQL type và phép chuyển đổi cuối còn phụ thuộc mapping/provider/driver. Không chuyển mọi đầu vào thành `String` rồi kỳ vọng provider luôn đoán đúng.

## 8. Null không tự có nghĩa “bỏ qua điều kiện”

Với query khai báo:

```jpql
where c.title = :title
```

truyền null không tự biến biểu thức thành `c.title is null` hoặc bỏ điều kiện. Trong ngữ nghĩa so sánh JPQL/SQL, so sánh với null có thể cho kết quả unknown và không chọn hàng như người gọi mong đợi.

Nếu muốn null có nghĩa “không áp dụng giá tối đa”, biểu diễn rõ:

```jpql
and (:maximumPrice is null or c.price <= :maximumPrice)
```

Đây là ý nghĩa riêng của query trong ví dụ. Cùng một parameter xuất hiện hai lần nhưng chỉ cần một argument `maximumPrice`.

Một số derived query cho phép xử lý null theo cách riêng, chẳng hạn điều kiện equality có thể được tạo thành `IS NULL`. Không lấy hành vi của method-name query để suy ra rằng một chuỗi `@Query` có `= :value` cũng tự thay đổi theo cùng cách.

Với native SQL, bind null còn có thể gặp vấn đề suy luận SQL type ở một số driver/database. Kiểm tra trên database đích; không thêm cast đặc thù một cách máy móc vào JPQL portable.

Nhiều điều kiện optional theo mẫu OR-null có thể làm query và execution plan khó tối ưu. Nếu bộ lọc động phức tạp, đánh giá Specification/Criteria hoặc cơ chế dựng predicate phù hợp thay vì một query có hàng chục nhánh null.

## 9. Collection và IN cần hợp đồng rỗng rõ ràng

Ví dụ gọi:

```java
repository.findForCategories(List.of(10L, 20L));
```

Collection chứa các giá trị cần so sánh, không phải một chuỗi `"10,20"` được database tự tách thành danh sách.

Đối với collection rỗng, provider/database có thể xử lý khác nhau. Không xây logic nghiệp vụ dựa vào giả định mọi phiên bản đều sinh một biểu thức tương đương false hoặc đều chấp nhận `IN ()`.

Nếu hợp đồng là “không có category được chọn thì không có kết quả”, chặn rõ ở service:

```java
public List<Course> findForSelectedCategories(Collection<Long> categoryIds) {
    if (categoryIds == null) {
        throw new IllegalArgumentException("categoryIds is required");
    }
    if (categoryIds.isEmpty()) {
        return List.of();
    }
    return repository.findForCategories(categoryIds);
}
```

Đoạn trích giả định service đã có dependency `repository`. Nếu null hoặc rỗng có nghĩa “mọi category”, cần một nhánh query khác theo chính sách đó, không để binding quyết định ngầm.

Cũng xác định có cho phép phần tử null trong collection không. Các giới hạn số bind parameters của database/driver có thể ảnh hưởng danh sách rất lớn; chia nhóm hoặc dùng giải pháp dữ liệu phù hợp khi cần, thay vì nhét một danh sách không giới hạn vào một query.

## 10. LIKE: wildcard là ngữ nghĩa tìm kiếm, không phải cú pháp được bind

Với:

```jpql
where c.title like :pattern
```

giá trị `"%JPA%"` có nghĩa tìm chuỗi chứa JPA theo quy tắc LIKE/collation tương ứng. Binding không tự làm `%` và `_` trở thành ký tự literal.

Nếu người dùng nhập `100%` và ý định là tìm đúng dấu phần trăm, cần escape wildcard. Repository ví dụ khai báo `escape '!'`, nên có thể dựng pattern literal ở service:

```java
static String literalContainsPattern(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is required");
    }
    String escaped = text
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
    return "%" + escaped + "%";
}
```

Sau đó:

```java
repository.findByTitlePattern(literalContainsPattern("100%"));
```

Thay escape character trước rồi mới xử lý `%`/`_` để không vô tình escape lại ký tự vừa thêm. Kiểm tra hành vi trên database/collation đích nếu tìm kiếm Unicode hoặc không phân biệt hoa thường là yêu cầu quan trọng.

Không đặt placeholder vào dấu nháy như một literal:

```jpql
where c.title = ':title'
```

Câu trên chứa chuỗi `:title`, không phải parameter cần bind. Với contains query, dùng pattern parameter hoặc biểu thức concat phù hợp; không tự ghép raw input vào chuỗi JPQL.

## 11. Pageable và Sort là tham số đặc biệt

Ví dụ phân trang:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

@Query(
        value = "select c from Course c where c.categoryId = :categoryId",
        countQuery = "select count(c) from Course c where c.categoryId = :categoryId")
Page<Course> findPageForCategory(
        @Param("categoryId") Long categoryId,
        Pageable pageable);
```

`Pageable` được hạ tầng xử lý để áp dụng phân trang/sort, không bind như một scalar `:pageable`. Không thêm `@Param("pageable")` hoặc placeholder tương ứng vào điều kiện giá trị.

Tương tự, `Sort` có vai trò đặc biệt khi method hỗ trợ nó. Các API này mong đợi đối tượng không null; dùng `Pageable.unpaged()` hoặc `Sort.unsorted()` khi không muốn giới hạn tương ứng. Không thêm đồng thời `Pageable` và `Sort` vào cùng method vì Pageable đã mang thông tin sort. [Special parameters của Spring Data](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)

Khi query có countQuery riêng, kiểm tra nó dùng cùng các điều kiện và tên bind phù hợp. Query dữ liệu đúng không tự chứng minh tổng số phần tử của Page đúng.

Nếu dùng positional query với tham số đặc biệt, cần hiểu vị trí của các tham số bindable trong Spring Data. Named parameters thường dễ đọc hơn khi signature có cả bộ lọc lẫn Pageable.

## 12. Không bind tên property hoặc hướng sắp xếp

Mẫu sai ý định:

```jpql
select c from Course c order by :propertyName
```

Truyền `"price"` không làm parameter trở thành property reference `c.price`. Nó vẫn là một giá trị được bind, không phải phần cấu trúc query.

Dùng `Sort`/`Pageable` theo khả năng của method và kiểm soát danh sách thuộc tính được phép từ phía API. Ví dụ ánh xạ một lựa chọn hợp lệ `PRICE_ASC` thành `Sort.by("price").ascending()` trong mã ứng dụng.

Không nối raw input làm tên bảng, tên cột hoặc `asc/desc` vào native SQL. Parameter binding giải quyết giá trị dữ liệu; phần cấu trúc động cần allowlist hoặc API dựng query phù hợp.

Ngay cả khi một framework hỗ trợ biểu thức sort mở rộng, đó cũng không phải lý do cho phép client gửi mọi biểu thức tùy ý. Giữ hợp đồng sort theo nhu cầu màn hình/nghiệp vụ.

## 13. Native SQL có thêm giới hạn về tính portable

Ví dụ Spring Data JPA với Hibernate thường hỗ trợ named binding trong native query:

```java
@Query(value = """
        select c.*
        from course_catalog c
        where c.category_id = :categoryId
          and c.price <= :maximumPrice
        """, nativeQuery = true)
List<Course> findNativeBelowPrice(
        @Param("categoryId") Long categoryId,
        @Param("maximumPrice") BigDecimal maximumPrice);
```

Khác JPQL:

- Dùng tên bảng/cột SQL thực tế.
- Cú pháp và function phụ thuộc database.
- Mapping kết quả phải phù hợp với return type.
- Parser, pagination và binding collection có thể có giới hạn theo phiên bản/provider.

Jakarta Persistence không yêu cầu named parameter của native query phải portable như named JPQL. Khi dùng khả năng của Spring Data/provider, kiểm chứng trên tổ hợp đang triển khai và không suy ra nó là bảo đảm chung cho mọi JPA implementation. [Named và positional parameters trong native queries](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Cũng phân biệt cú pháp `?1` trong query method của Spring Data với placeholder JDBC `?` khi tự dùng PreparedStatement. Không chuyển query nguyên văn giữa các API rồi bỏ qua quy tắc của lớp đang bind.

## 14. Kiểm thử bằng dữ liệu phát hiện lỗi hoán đổi

Dữ liệu thử nên có các hàng:

| Category | Giá | Mục đích |
|---:|---:|---|
| 10 | 50 | Nhỏ hơn minimum |
| 10 | 100 | Đúng biên minimum |
| 10 | 200 | Đúng biên maximum |
| 10 | 250 | Lớn hơn maximum |
| 20 | 150 | Trong khoảng giá nhưng sai category |

Không chỉ dùng một hàng có giá bất kỳ; dữ liệu như vậy có thể không phát hiện khi min/max bị gán sai hoặc một điều kiện bị thiếu.

Ví dụ integration test với entity/repository đã trình bày:

```java
import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class CourseParameterBindingTest {
    @Autowired
    CourseRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void namedAndPositionalQueriesBindTheSameRange() {
        repository.saveAll(List.of(
                new Course("Below", 10L, new BigDecimal("50.00")),
                new Course("Lower boundary", 10L, new BigDecimal("100.00")),
                new Course("Upper boundary", 10L, new BigDecimal("200.00")),
                new Course("Above", 10L, new BigDecimal("250.00")),
                new Course("Other category", 20L, new BigDecimal("150.00"))));
        entityManager.flush();
        entityManager.clear();

        List<Course> positional = repository.findInRangeByPosition(
                10L, new BigDecimal("100.00"), new BigDecimal("200.00"));
        List<Course> named = repository.findInRangeByName(
                new BigDecimal("200.00"), 10L, new BigDecimal("100.00"));

        assertThat(positional).extracting(Course::getTitle)
                .containsExactly("Lower boundary", "Upper boundary");
        assertThat(named).extracting(Course::getId)
                .containsExactlyElementsOf(
                        positional.stream().map(Course::getId).toList());
    }

    @Test
    void apostropheIsBoundAsPartOfTheValue() {
        repository.saveAndFlush(new Course(
                "JPA O'Reilly", 10L, new BigDecimal("100.00")));
        entityManager.clear();

        assertThat(repository.findByExactTitle("JPA O'Reilly"))
                .extracting(Course::getTitle)
                .containsExactly("JPA O'Reilly");
    }
}
```

Các test cần môi trường dữ liệu cô lập theo thiết kế suite. Khi dùng native SQL hoặc hành vi đặc thù DB, chạy test trên database đích thay vì coi một embedded database là bằng chứng đầy đủ.

Test không cần assert nguyên văn toàn bộ SQL sinh ra để chứng minh binding. Kết quả được thiết kế phân biệt các điều kiện thường có giá trị hơn một snapshot SQL nhạy với phiên bản provider.

## 15. Những tình huống nên bổ sung vào ma trận test

| Tình huống | Điều cần xác nhận |
|---|---|
| Giá đúng min/max | Boundary được hiểu đúng theo between/so sánh |
| Hai argument cùng kiểu bị đổi thứ tự | Test phát hiện sai nghĩa, không chỉ lỗi type |
| Placeholder lặp lại | Một argument được dùng nhất quán |
| `maximumPrice=null` | Thực hiện đúng hợp đồng optional, không tự suy đoán |
| Collection một/nhiều phần tử | Kết quả theo IN đúng |
| Collection rỗng/null | Service thực hiện chính sách đã chọn |
| Chuỗi chứa dấu nháy | Giá trị được bind mà không ghép query |
| Chuỗi chứa `%`, `_`, `!` | LIKE wildcard/literal theo hợp đồng |
| Query có Pageable | Content và count cùng phạm vi |
| Native query | Binding/type và cú pháp đúng trên database triển khai |

Lỗi không khớp tên có thể được phát hiện khi khởi tạo repository hoặc muộn hơn khi method được thực thi, tùy bootstrap mode và loại query. Không chỉ kiểm tra ứng dụng khởi động rồi kết luận mọi query method đã được chạy và bind đúng.

## 16. Chẩn đoán lỗi binding

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Không tìm thấy named parameter | Placeholder và @Param khác tên/case | Đối chiếu từng tên, bỏ dấu `:` trong annotation |
| Không biết tên argument | Bỏ @Param nhưng artifact không có metadata cần thiết | Thêm @Param hoặc chuẩn hóa `-parameters` |
| Query trả rỗng dù dữ liệu có | Min/max đảo, null comparison hoặc filter sai | Dùng fixture có biên và kiểm tra giá trị truyền |
| Giá trị bị hiểu sai type | Java type/mapping/SQL type không phù hợp | Dùng kiểu rõ ràng, kiểm tra provider/driver |
| IN rỗng lỗi trên một DB | Dựa vào hành vi không ổn định | Chặn theo chính sách ở service hoặc query động |
| Sort không thay đổi như mong đợi | Đã bind tên property như string value | Dùng Sort/Pageable hoặc query builder |
| Placeholder nằm trong dấu nháy | Nó trở thành literal | Đặt placeholder đúng cú pháp, bind pattern riêng |
| Query content đúng nhưng total sai | countQuery thiếu điều kiện hoặc tên tham số lệch | Kiểm thử cả content và tổng |
| Named native query chỉ chạy ở một provider | Phụ thuộc khả năng ngoài bảo đảm portable | Ghi rõ dependency và integration test DB đích |

Khi bật SQL/bind logging để chẩn đoán, giới hạn môi trường và dữ liệu. Giá trị bind có thể chứa thông tin nhạy cảm; không giữ log chi tiết ngoài phạm vi cần thiết của quá trình điều tra.

## 17. Bài thực hành

Với `CourseRepository`:

1. Viết query khoảng giá bằng positional parameters và named parameters.
2. Dùng dữ liệu biên để chứng minh hai method trả cùng tập hàng.
3. Đổi thứ tự hai tham số cùng kiểu trong lab, xác nhận test phát hiện lỗi rồi khôi phục.
4. Bổ sung một filter optional với ý nghĩa null được ghi rõ.
5. Thiết kế chính sách null/rỗng cho collection category.
6. Thêm LIKE search có phân biệt pattern do hệ thống tạo và literal người dùng nhập.
7. Thêm phân trang, kiểm tra tổng count cùng phạm vi filter.
8. Nếu có native query, ghi rõ database/provider và chạy integration test tương ứng.

Khi review, lập một bảng placeholder→argument cho từng query phức tạp. Việc này thường phát hiện lỗi nhanh hơn nhìn các tên gần giống nhau trong một method dài.

## 18. Tiêu chí hoàn thành

Sau bài học, cần làm được:

- Bind đúng `?1` từ vị trí 1 và hiểu rủi ro đổi thứ tự.
- Dùng `:name` cùng `@Param("name")` đúng import, tên và case.
- Biết điều kiện bỏ @Param dựa trên metadata compiler.
- Tách giá trị bindable khỏi Pageable/Sort và cấu trúc query.
- Xác định hợp đồng null, collection rỗng và LIKE wildcard.
- Phân biệt binding JPQL, native query và JDBC.
- Kiểm thử bằng dữ liệu phát hiện lỗi nghĩa, không chỉ lỗi cú pháp.

Parameter binding làm mối nối giữa hợp đồng method và điều kiện truy vấn trở nên rõ ràng. Khi tên/vị trí, type và ý nghĩa đầu vào được thiết kế cùng nhau, repository dễ refactor hơn và ít có những query vẫn chạy nhưng lọc sai dữ liệu.