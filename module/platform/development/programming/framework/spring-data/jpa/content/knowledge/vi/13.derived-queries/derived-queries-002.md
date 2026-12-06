# Query lookup strategy: CREATE, USE_DECLARED_QUERY và CREATE_IF_NOT_FOUND

Khi khai báo một phương thức truy vấn trong Spring Data JPA, bạn có thể viết điều kiện ngay trong tên phương thức hoặc cung cấp truy vấn bằng `@Query`, JPA named query và các cơ chế khai báo được hỗ trợ. **Query lookup strategy quyết định Spring Data lấy định nghĩa truy vấn từ đâu.**

Quyết định này ảnh hưởng đến cách khởi tạo repository, thời điểm phát hiện cấu hình thiếu và cả ý nghĩa của truy vấn. Nó không quyết định câu SQL nào có chi phí thấp nhất trong cơ sở dữ liệu. Với tầng persistence của một nền tảng học tập, hiểu đúng strategy giúp bạn thay một derived query bằng JPQL mà vẫn kiểm soát được hành vi của API.

Bài học dùng `jakarta.persistence` và API Spring Data JPA theo dòng Spring Boot 3 / Spring Data JPA 3.x. Các ví dụ là một mô hình minh họa tự chứa; dự án cần có Spring Data JPA, cấu hình persistence và cơ sở dữ liệu phù hợp.

## 1. Strategy giải quyết câu hỏi nào?

Xét hai phương thức:

```java
List<Course> findByCategoryOrderByCodeAsc(String category);

@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    order by c.code asc
    """)
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

Phương thức đầu có thể được phân tích thành điều kiện `category = ?` và thứ tự theo `code`. Phương thức sau đã có một JPQL rõ ràng và tên mang ý nghĩa nghiệp vụ.

Khi repository được tạo, Spring Data cần xác định:

- Có tìm một truy vấn khai báo cho phương thức hay không?
- Nếu không có, có được phép phân tích tên phương thức hay không?
- Nếu cả hai cách đều không tạo được truy vấn hợp lệ, phải báo lỗi ở đâu?

Đây là phần việc của query lookup strategy. Sau khi đã có truy vấn, JPA provider mới tham gia chuyển cách biểu diễn truy vấn sang SQL và cơ sở dữ liệu thực thi SQL theo kế hoạch của nó.

```text
Phương thức repository
        |
        v
Query lookup strategy
        |
        +-- Định nghĩa truy vấn khai báo
        |
        +-- Truy vấn suy diễn từ tên
        |
        v
JPA provider và SQL
        |
        v
Cơ sở dữ liệu
```

Cần phân biệt hai từ gần nhau: “query lookup” là tìm cách định nghĩa truy vấn cho phương thức; “query execution” là chạy truy vấn với tham số cụ thể.

## 2. Ba lựa chọn trong một bảng

| Strategy | Nguồn định nghĩa được chọn | Khi thiếu truy vấn khai báo | Có suy diễn từ tên? |
| --- | --- | --- | --- |
| `CREATE` | Tạo truy vấn từ tên phương thức | Không dùng việc tìm khai báo làm bước lựa chọn | Có |
| `USE_DECLARED_QUERY` | Truy vấn đã được khai báo | Báo lỗi, không tự suy diễn | Không |
| `CREATE_IF_NOT_FOUND` | Ưu tiên khai báo; thiếu thì tạo từ tên | Chuyển sang phân tích tên | Có, khi không tìm thấy khai báo |

`CREATE_IF_NOT_FOUND` là mặc định. Đây là mô tả của hạ tầng repository; Spring Data JPA hỗ trợ cả ba lựa chọn này. [Tài liệu Query Lookup Strategies](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.query-methods.query-lookup-strategies).

Bảng trên nói về **query method cần được phân giải**. Các thao tác nền có sẵn như `save`, `findById`, `deleteById` có phần triển khai của repository cơ sở; chúng không đột nhiên phải có `@Query` chỉ vì bạn chọn `USE_DECLARED_QUERY`. Tương tự, một phương thức do repository fragment tự triển khai được xử lý bởi phần triển khai đó.

## 3. Mô hình dữ liệu cho các ví dụ

Một khóa học có mã, tên, nhóm nội dung và trạng thái xuất bản. Dùng `code` để kiểm tra kết quả giúp ta tránh phụ thuộc vào ID tự sinh.

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            String category,
            boolean published) {
        this.code = code;
        this.title = title;
        this.category = category;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public boolean isPublished() {
        return published;
    }
}
```

Dữ liệu mẫu:

| code | title | category | published |
| --- | --- | --- | --- |
| S-01 | Spring căn bản | spring | true |
| S-02 | Spring nội bộ | spring | false |
| J-01 | Java căn bản | java | true |

Với tham số `"spring"`:

- Truy vấn chỉ lọc theo `category` phải trả `S-01, S-02`.
- Truy vấn lọc `category` và `published = true` phải chỉ trả `S-01`.

Sự khác biệt này giúp phát hiện trường hợp strategy đã chọn một định nghĩa khác với điều người viết mong đợi.

## 4. CREATE: lấy tên phương thức làm định nghĩa

Với `CREATE`, repository có thể khai báo:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByCategoryOrderByCodeAsc(String category);

    List<Course> findByCategoryAndPublishedTrueOrderByCodeAsc(
        String category
    );
}
```

Ý nghĩa hai phương thức lần lượt tương ứng với:

```jpql
select c
from Course c
where c.category = :category
order by c.code asc
```

và:

```jpql
select c
from Course c
where c.category = :category
  and c.published = true
order by c.code asc
```

Các đoạn JPQL ở đây diễn giải ý nghĩa để học; không có nghĩa Spring Data phải dựng đúng nguyên văn những chuỗi đó. Trong JPA, truy vấn suy diễn được xây dựng qua Criteria API. Tên thuộc tính được kiểm tra theo mô hình Java của entity. [Tài liệu Query Creation của Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.query-creation).

Ví dụ, `findByCategoryName` sẽ không tự biết cột SQL nào bạn muốn nếu entity chỉ có thuộc tính `category`. Đổi tên cột bằng `@Column(name = "...")` cũng không làm parser đổi sang đọc tên cột.

### CREATE không phải “ưu tiên tên nhưng vẫn dùng @Query khi cần”

Đây là chỗ dễ gây nhầm lẫn. Trong cơ chế JPA thông thường đang xét, `CREATE` chọn nhánh tạo truy vấn từ tên. Bạn không thể dựa vào `@Query` để cứu một tên không suy diễn được.

Chẳng hạn:

```java
@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    """)
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

Tên `listPublishedInCategory` có thể rất rõ với người đọc, nhưng không phải một tên derived query hợp lệ cho mô hình này. Khi dùng `CREATE`, sự hiện diện của chuỗi JPQL không biến strategy thành cơ chế ưu tiên khai báo.

Trong mã nguồn Spring Data JPA 3.5, nhánh `CREATE` khởi tạo `PartTreeJpaQuery`, còn nhánh kết hợp mới gọi bước tìm khai báo trước. Đây là cơ sở để giải thích hành vi của ví dụ, không phải API nội bộ cần gọi trong ứng dụng. [Mã nguồn JpaQueryLookupStrategy](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryLookupStrategy.java).

Vì vậy, chọn `CREATE` cho cả một nhóm repository đồng nghĩa với việc các query method trong nhóm phải phù hợp với hướng suy diễn từ tên.

## 5. USE_DECLARED_QUERY: yêu cầu định nghĩa đã được khai báo

Với `USE_DECLARED_QUERY`, phương thức nghiệp vụ có thể viết:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    @Query("""
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """)
    List<Course> listPublishedInCategory(
        @Param("category") String category
    );
}
```

Phương thức này có khai báo JPQL nên không cần tên theo mẫu `findBy...`.

Ngược lại, nếu thêm:

```java
List<Course> findByCategoryOrderByCodeAsc(String category);
```

mà không có khai báo tương ứng ở nơi khác, repository sẽ không hợp lệ theo strategy này. Việc tên phương thức có thể suy diễn hoàn toàn được không thay đổi chính sách “phải có khai báo”.

Trong ứng dụng có một nhóm repository được yêu cầu thể hiện rõ mọi truy vấn nghiệp vụ, lựa chọn này giúp phát hiện phương thức bị quên định nghĩa. Tuy nhiên, nó không chứng minh truy vấn đúng nghiệp vụ, không tự kiểm tra kế hoạch thực thi và không thay thế kiểm thử với dữ liệu.

Cũng không nên diễn giải `USE_DECLARED_QUERY` thành “mọi truy vấn đều phải dùng SQL viết tay”. `@Query` mặc định chứa JPQL. JPA named query cũng có thể là JPQL. Native SQL là một lựa chọn riêng.

## 6. CREATE_IF_NOT_FOUND: ưu tiên khai báo rồi mới suy diễn

Đây là chế độ cho phép repository pha trộn hai cách:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByCategoryOrderByCodeAsc(String category);

    @Query("""
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """)
    List<Course> listPublishedInCategory(
        @Param("category") String category
    );
}
```

Với dữ liệu mẫu:

```text
findByCategoryOrderByCodeAsc("spring")
=> [S-01, S-02]

listPublishedInCategory("spring")
=> [S-01]
```

Luồng xử lý có thể diễn giải như sau:

```mermaid
flowchart TD
    A[Query method] --> B{Tìm thấy khai báo?}
    B -->|Có| C[Tạo truy vấn từ khai báo]
    B -->|Không| D[Phân tích tên phương thức]
    C --> E{Hợp lệ?}
    E -->|Có| F[Sẵn sàng thực thi]
    E -->|Không| G[Báo lỗi]
    D --> H{Tên và thuộc tính hợp lệ?}
    H -->|Có| F
    H -->|Không| G
```

**“Không tìm thấy” và “tìm thấy nhưng sai” là hai trường hợp khác nhau.**

Ví dụ này có tên suy diễn hợp lệ nhưng JPQL khai báo sai thuộc tính:

```java
@Query("""
    select c
    from Course c
    where c.missingCategory = :category
    """)
List<Course> findByCategoryOrderByCodeAsc(
    @Param("category") String category
);
```

Với `CREATE_IF_NOT_FOUND`, không nên kỳ vọng Spring Data bỏ JPQL lỗi rồi chạy truy vấn suy diễn theo `category`. Một khai báo đã được chọn mà không tạo được truy vấn phải được sửa. Nhánh fallback không phải cơ chế bắt mọi exception của khai báo. Có thể thấy rõ trong mã nguồn: strategy kết hợp chỉ chuyển nhánh khi bước lookup trả về dấu hiệu không có truy vấn. [Mã nguồn nhánh CreateIfNotFoundQueryLookupStrategy](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryLookupStrategy.java).

Cách xử lý này giúp một lỗi đánh máy không âm thầm biến thành truy vấn khác.

## 7. “Declared query” không chỉ là @Query

Trong Spring Data JPA, những nguồn khai báo thường gặp gồm:

| Nguồn | Ví dụ nơi đặt định nghĩa | Điểm cần kiểm tra |
| --- | --- | --- |
| `@Query` trên query method | Repository interface | Chuỗi JPQL/SQL và tham số |
| JPA `@NamedQuery` | Metadata của entity | Tên named query và JPQL |
| Named query trong `META-INF/orm.xml` | Cấu hình JPA | Tài nguyên phải được persistence unit nạp |
| Spring Data named query properties | Mặc định `META-INF/jpa-named-queries.properties` | Khóa tên và vị trí tài nguyên |

JPA named query theo quy ước dùng dạng `TênDomain.TênPhươngThức`. Ví dụ, bổ sung khai báo dưới đây lên entity `Course`:

```java
@NamedQuery(
    name = "Course.listPublishedInCategory",
    query = """
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """
)
```

Thêm import `jakarta.persistence.NamedQuery`. Khi đó repository có thể khai báo phương thức không có chuỗi `@Query`:

```java
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

Ví dụ named query là **một cách thay thế** cho chuỗi `@Query` ở phần trước. Đừng thêm nhiều định nghĩa giống nhau chỉ để làm cho cấu hình có vẻ đầy đủ.

Một `@Query` có chuỗi truy vấn trên phương thức được ưu tiên hơn JPA named query theo quy ước. Điều này cho phép điều chỉnh truy vấn ngay tại repository, nhưng cũng đòi hỏi người bảo trì kiểm tra cả khai báo trên phương thức thay vì chỉ nhìn entity. [Tài liệu JPA Named Queries và @Query](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.named-queries).

Đối với properties, `@EnableJpaRepositories` có thuộc tính `namedQueriesLocation`; giá trị mặc định của vị trí tra cứu là `META-INF/jpa-named-queries.properties`. Không nhầm tệp này với `orm.xml`: một bên là cơ chế tài nguyên named queries của Spring Data, bên kia là metadata JPA. [API EnableJpaRepositories](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html).

Trong thực tế chẩn đoán, một phương thức “không có `@Query` mà vẫn chạy” có thể đã tìm thấy named query. Chưa kiểm tra các nguồn này thì chưa thể kết luận nó đang được suy diễn từ tên.

## 8. Cấu hình strategy bằng Java

Đặt strategy trên cấu hình tạo nhóm repository:

```java
package com.example.learning;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = CourseRepository.class,
    queryLookupStrategy =
        QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
public class JpaRepositoryConfig {
}
```

Muốn chuyển chính sách, thay enum bằng:

```java
QueryLookupStrategy.Key.CREATE
```

hoặc:

```java
QueryLookupStrategy.Key.USE_DECLARED_QUERY
```

`basePackageClasses` xác định package được quét dựa trên lớp được chỉ định. Nếu muốn dùng các strategy khác nhau trong cùng ứng dụng, tách repository thành các package có phạm vi quét rõ ràng rồi tạo các cấu hình tương ứng. Tránh để hai cấu hình cùng đăng ký một repository.

Đây là cấu hình của hạ tầng repository, không phải annotation đặt riêng lên một query method. Cũng không nên tự tạo một khóa `application.yml` chỉ dựa vào tên enum rồi giả định Spring Boot sẽ hiểu nó. Ví dụ Java ở trên thể hiện trực tiếp API cần cấu hình.

Trong ứng dụng Spring Boot đã có cấu hình repository tường minh, hãy sửa cấu hình đang quản lý package đó. Khi bổ sung cấu hình mới, cần kiểm tra phạm vi quét repository, entity và persistence unit, đặc biệt nếu có nhiều datasource. Đổi lookup strategy không tự chuyển repository sang một `EntityManagerFactory` khác.

## 9. Một tên phương thức, hai kết quả khác nhau

Xét một repository chỉ có query method sau:

```java
@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    order by c.code asc
    """)
List<Course> findByCategoryOrderByCodeAsc(
    @Param("category") String category
);
```

Tên phương thức chỉ chứa điều kiện category. Chuỗi JPQL lại có thêm điều kiện published.

| Strategy | Định nghĩa quyết định điều kiện | Kết quả với `"spring"` |
| --- | --- | --- |
| `CREATE` | Tên `findByCategoryOrderByCodeAsc` | `S-01, S-02` |
| `USE_DECLARED_QUERY` | Chuỗi `@Query` | `S-01` |
| `CREATE_IF_NOT_FOUND` | Chuỗi `@Query` | `S-01` |

Đây là ví dụ có chủ đích để quan sát strategy. Trong mã sản phẩm, tên `findPublishedByCategory` cũng không có nghĩa parser tự thêm điều kiện `published = true`: phần mô tả nằm trước `By` không tự biến thành predicate. Với derived query, hãy dùng biểu thức rõ ràng như `findByCategoryAndPublishedTrue...`.

Bài học thực tế là không đổi strategy như một thao tác cấu hình vô hại. Nếu cùng một phương thức có nhiều cách diễn giải, việc thay strategy có thể bỏ một điều kiện nghiệp vụ mà ứng dụng vẫn khởi động thành công.

Một nhóm dùng `CREATE_IF_NOT_FOUND` cũng cần để ý việc xóa `@Query`: nếu tên vẫn suy diễn hợp lệ, ứng dụng có thể tiếp tục chạy nhưng chuyển sang một truy vấn có ý nghĩa khác.

## 10. Ma trận dự đoán trước khi chạy

Giả sử không có named query hay custom implementation bổ sung:

| Trường hợp | `CREATE` | `USE_DECLARED_QUERY` | `CREATE_IF_NOT_FOUND` |
| --- | --- | --- | --- |
| Tên suy diễn hợp lệ, không khai báo | Tạo từ tên | Lỗi thiếu khai báo | Tạo từ tên |
| Tên không suy diễn được, `@Query` hợp lệ | Lỗi phân tích tên | Dùng khai báo | Dùng khai báo |
| Tên suy diễn hợp lệ, `@Query` hợp lệ | Tạo từ tên | Dùng khai báo | Dùng khai báo |
| Tên suy diễn hợp lệ, `@Query` sai thuộc tính JPQL | Tạo từ tên trong ví dụ này | Lỗi khai báo | Lỗi khai báo |
| Tên suy diễn sai, không khai báo | Lỗi tên/thuộc tính | Lỗi thiếu khai báo | Lỗi tên/thuộc tính |

Ma trận này mô tả các query method đọc đơn giản trong bài, không mở rộng thành cam kết cho mọi annotation đặc biệt hay mọi JPA provider. Các lỗi metadata JPA độc lập, chẳng hạn một `@NamedQuery` không hợp lệ được provider kiểm tra khi tạo persistence unit, vẫn có thể làm ứng dụng lỗi ngay cả khi query method không chọn nó.

Để xác định chính xác một lỗi, cần biết cả strategy, nguồn khai báo, quá trình bootstrap và phiên bản thư viện.

## 11. Lỗi xuất hiện khi nào?

Với bootstrap mặc định, repository thường được khởi tạo và kiểm tra khi ứng dụng khởi động. Do đó, tên thuộc tính sai hoặc thiếu khai báo thường làm application context không khởi tạo thành công.

Tuy nhiên, thời điểm còn phụ thuộc cách bootstrap:

| Bootstrap mode | Điều cần hiểu khi kiểm tra query method |
| --- | --- |
| `DEFAULT` | Repository thường được tạo sớm |
| `LAZY` | Việc tạo và kiểm tra repository có thể đợi đến lần tương tác đầu tiên |
| `DEFERRED` | Việc khởi tạo được kích hoạt ở giai đoạn context refresh trước khi quá trình khởi động hoàn tất |

Không đồng nhất lookup strategy với bootstrap mode: một cái chọn cách tìm truy vấn; một cái ảnh hưởng thời điểm repository được khởi tạo. [Tài liệu Bootstrap Mode](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html#jpa.bootstrap-mode).

Cũng cần phân biệt “repository tạo thành công” với “mọi truy vấn chắc chắn chạy thành công”. Lỗi SQL phụ thuộc database, quyền truy cập, schema thực tế hoặc dữ liệu có thể chỉ lộ khi thực thi. Đặc biệt, native SQL không có cùng mức kiểm tra ngữ nghĩa ở bước tạo truy vấn như JPQL.

Không nên dùng `LAZY` để xem như đã sửa lỗi truy vấn: nó có thể chỉ dời lỗi sang request đầu tiên.

## 12. Kiểm chứng bằng kiểm thử có dữ liệu phân biệt

Có thể kiểm tra từng cấu hình bằng application context riêng. Để tập trung vào lựa chọn strategy, ví dụ sau tạo repository qua `JpaRepositoryFactory` trong một JPA test có transaction.

Giả định:

- Entity `Course` ở phần 3 nằm trong phạm vi entity scan của ứng dụng.
- Dự án Spring Boot 3 có `spring-boot-starter-data-jpa`, `spring-boot-starter-test` và cơ sở dữ liệu nhúng dành cho test, ví dụ H2.
- Có cấu hình ứng dụng Spring Boot mà `@DataJpaTest` tìm được.
- Không bổ sung named query cho các phương thức của bài test dưới đây.

Đặt tệp test trong package `com.example.learning`:

```java
package com.example.learning;

import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactory;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;
import org.springframework.data.repository.query.QueryLookupStrategy.Key;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
class QueryLookupStrategyTest {

    @PersistenceContext
    EntityManager entityManager;

    @BeforeEach
    void insertCourses() {
        entityManager.persist(
            new Course("S-01", "Spring căn bản", "spring", true)
        );
        entityManager.persist(
            new Course("S-02", "Spring nội bộ", "spring", false)
        );
        entityManager.persist(
            new Course("J-01", "Java căn bản", "java", true)
        );
        entityManager.flush();
        entityManager.clear();
    }

    @ParameterizedTest
    @EnumSource(
        value = Key.class,
        names = {"CREATE", "CREATE_IF_NOT_FOUND"}
    )
    void derivesWhenAllowed(Key key) {
        OnlyDerivedRepository repository =
            repository(OnlyDerivedRepository.class, key);

        assertThat(
            repository.findByCategoryOrderByCodeAsc("spring")
        )
            .extracting(Course::getCode)
            .containsExactly("S-01", "S-02");
    }

    @Test
    void declaredOnlyRejectsMissingDeclaration() {
        assertThatThrownBy(() ->
            repository(
                OnlyDerivedRepository.class,
                Key.USE_DECLARED_QUERY
            )
        ).isInstanceOf(RuntimeException.class);
    }

    @ParameterizedTest
    @EnumSource(Key.class)
    void strategyChangesWhichDefinitionIsUsed(Key key) {
        ConflictingRepository repository =
            repository(ConflictingRepository.class, key);

        List<Course> result =
            repository.findByCategoryOrderByCodeAsc("spring");

        if (key == Key.CREATE) {
            assertThat(result)
                .extracting(Course::getCode)
                .containsExactly("S-01", "S-02");
        } else {
            assertThat(result)
                .extracting(Course::getCode)
                .containsExactly("S-01");
        }
    }

    @Test
    void invalidDeclarationDoesNotFallBackToMethodName() {
        assertThatThrownBy(() ->
            repository(
                InvalidDeclaredRepository.class,
                Key.CREATE_IF_NOT_FOUND
            )
        )
            .isInstanceOf(RuntimeException.class)
            .hasStackTraceContaining("missingCategory");
    }

    private <R> R repository(Class<R> type, Key key) {
        JpaRepositoryFactory factory =
            new JpaRepositoryFactory(entityManager);
        factory.setQueryLookupStrategyKey(key);
        return factory.getRepository(type);
    }

    @NoRepositoryBean
    interface OnlyDerivedRepository
            extends Repository<Course, Long> {

        List<Course> findByCategoryOrderByCodeAsc(
            String category
        );
    }

    @NoRepositoryBean
    interface ConflictingRepository
            extends Repository<Course, Long> {

        @Query("""
            select c
            from Course c
            where c.category = :category
              and c.published = true
            order by c.code asc
            """)
        List<Course> findByCategoryOrderByCodeAsc(
            @Param("category") String category
        );
    }

    @NoRepositoryBean
    interface InvalidDeclaredRepository
            extends Repository<Course, Long> {

        @Query("""
            select c
            from Course c
            where c.missingCategory = :category
            """)
        List<Course> findByCategoryOrderByCodeAsc(
            @Param("category") String category
        );
    }
}
```

`@NoRepositoryBean` ở đây ngăn các interface thử nghiệm trở thành repository bean do quét tự động; test vẫn truyền chúng trực tiếp cho factory để khảo sát từng strategy.

Các API công khai `JpaRepositoryFactory(EntityManager)`, `setQueryLookupStrategyKey` và `getRepository` cung cấp cách tạo proxy trong bài thử này. [API JpaRepositoryFactory](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactory.html), [API RepositoryFactorySupport](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html).

Điểm quan trọng của phép thử là **assert nội dung kết quả**, không chỉ assert repository tạo thành công. Nếu dữ liệu chỉ có khóa học đã xuất bản, truy vấn có và không có `published = true` sẽ cùng trả một kết quả; phép thử sẽ không phát hiện khác biệt.

Test tạo factory trực tiếp không xác minh rằng cấu hình `@EnableJpaRepositories` của ứng dụng đã quét đúng package hay dùng đúng persistence unit. Đó là việc của kiểm thử cấu hình ở mức application context. Exception được bọc có thể thay đổi theo phiên bản, nên ví dụ không ràng buộc mọi trường hợp thiếu khai báo vào một lớp exception nội bộ cụ thể.

## 13. Những việc strategy không tự làm

### Không thay thế ranh giới giao dịch

Dùng derived query hay `@Query` không tự trả lời việc nghiệp vụ cần đọc nhất quán trong cùng transaction hay cần ghi nhiều entity một cách nguyên tử. Hãy đặt ranh giới transaction theo use case ở service hoặc theo chính sách transaction của ứng dụng.

### Không bảo đảm hiệu năng

Hai cách định nghĩa có thể tạo điều kiện tương đương nhưng hiệu năng còn phụ thuộc join, fetch, index, phân trang, lượng dữ liệu và database. Chọn `USE_DECLARED_QUERY` không có nghĩa câu truy vấn đã được tối ưu. Chọn `CREATE` cũng không có nghĩa cơ sở dữ liệu luôn chạy kém hơn.

### Không tạo điều kiện nghiệp vụ bị thiếu

Tên `findByCategory` không tự biết chỉ được xem khóa học đã xuất bản. Nếu điều kiện quyền truy cập hoặc trạng thái phải có, bạn cần thể hiện nó trong truy vấn hoặc cơ chế bảo vệ phù hợp, rồi kiểm thử trên dữ liệu có khả năng vi phạm điều kiện.

### Không biến mọi method thành query method

Các phương thức CRUD nền, default method có thân và repository fragment có cơ chế thực thi riêng. Khi gặp lỗi ở một phương thức, hãy xác định nó có thực sự đang qua query lookup hay không trước khi đổi strategy.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Tên `findBy...` có vẻ đúng nhưng repository lỗi thiếu khai báo | Đang dùng `USE_DECLARED_QUERY` | Thêm khai báo đúng hoặc chọn chính sách cho phép suy diễn |
| Có `@Query` nhưng lỗi nói không tìm thấy thuộc tính từ tên method | Đang dùng `CREATE`, hoặc method khác mới là nguồn lỗi | Xác định đúng method và cấu hình tạo repository |
| Xóa `@Query` mà ứng dụng vẫn chạy, kết quả khác trước | `CREATE_IF_NOT_FOUND` đã suy diễn từ tên | So sánh điều kiện cũ và mới bằng dữ liệu phân biệt |
| Sửa tên method làm named query không còn được chọn | Tên quy ước domain.method đã thay đổi | Cập nhật tên khai báo và test |
| `@Query` sai mà không thấy fallback | Khai báo có tồn tại nhưng không hợp lệ | Sửa JPQL, property hoặc binding |
| Đổi strategy trong một config nhưng repository không đổi hành vi | Config không quản lý package đó, hoặc có cấu hình quét khác | Kiểm tra phạm vi đăng ký bean |
| Startup thành công nhưng lần gọi đầu mới lỗi | Bootstrap lazy hoặc lỗi chỉ phát sinh lúc chạy | Xác định giai đoạn lỗi thay vì kết luận strategy không được áp dụng |

Một cách đọc stack trace hữu ích là lần từ tên bean repository đến tên query method, rồi đến nguyên nhân sâu nhất. Exception ngoài cùng kiểu không tạo được bean chỉ cho biết hậu quả; thông tin như thuộc tính không tồn tại, truy vấn không hợp lệ hoặc thiếu khai báo mới giúp sửa đúng chỗ.

Không đổi từ `USE_DECLARED_QUERY` sang `CREATE_IF_NOT_FOUND` chỉ để làm biến mất lỗi mà chưa hiểu phương thức sẽ chạy điều kiện nào sau thay đổi.

## 15. Chọn strategy và thay đổi có kiểm soát

Một quy trình thực tế:

1. Xác định chính sách của nhóm repository: cho phép pha trộn hay yêu cầu khai báo mọi truy vấn nghiệp vụ.
2. Ghi rõ package nào được cấu hình bởi `@EnableJpaRepositories` nào.
3. Kiểm tra những method có tên suy diễn hợp lệ nhưng khai báo bổ sung điều kiện khác.
4. Viết dữ liệu mẫu phân biệt các điều kiện quan trọng, như khóa học chưa xuất bản.
5. Khởi tạo repository và chạy query trên môi trường test phù hợp.
6. Khi dùng native SQL hoặc tính năng riêng của database, kiểm tra trên đúng hệ quản trị cần hỗ trợ.
7. Khi đổi strategy, đánh giá lại cả truy vấn vẫn chạy thành công; lỗi khởi tạo không phải tín hiệu duy nhất.

`CREATE_IF_NOT_FOUND` phù hợp với một repository kết hợp truy vấn đơn giản theo tên và các truy vấn cần diễn đạt rõ bằng JPQL. `USE_DECLARED_QUERY` thể hiện yêu cầu mọi query method thuộc phạm vi đó phải có khai báo. `CREATE` thể hiện lựa chọn suy diễn từ tên cho các query method.

Đây là lựa chọn về cách định nghĩa và bảo trì truy vấn. Để quyết định, hãy bắt đầu từ chính sách của codebase và độ rõ của truy vấn, rồi xác minh hành vi bằng kết quả thực tế.

## 16. Bài thực hành

Dùng entity và dữ liệu mẫu ở trên để thực hiện các thay đổi trong từng biến thể riêng:

1. Chỉ giữ `findByCategoryOrderByCodeAsc` không có khai báo. Dự đoán kết quả hoặc lỗi dưới cả ba strategy.
2. Thêm `@Query` lọc `published = true` vào cùng phương thức. Giải thích vì sao `CREATE` và hai strategy còn lại cho kết quả khác nhau.
3. Chuyển tên thành `listPublishedInCategory` và giữ JPQL hợp lệ. Xác định strategy nào còn phù hợp.
4. Đánh máy sai `c.category` thành `c.missingCategory`. Quan sát lỗi khi dùng `CREATE_IF_NOT_FOUND`.
5. Thay chuỗi `@Query` bằng JPA named query theo quy ước. Sau đó đổi tên method và kiểm tra lại lookup.
6. Xóa điều kiện published trong một phiên bản truy vấn và kiểm tra xem test có phát hiện khóa học `S-02` bị trả về hay không.

Sau bài thực hành, bạn cần giải thích được nguồn định nghĩa của từng query method, lý do fallback xảy ra hoặc không xảy ra, và vì sao một lần khởi động thành công chưa đủ chứng minh truy vấn đúng yêu cầu.
