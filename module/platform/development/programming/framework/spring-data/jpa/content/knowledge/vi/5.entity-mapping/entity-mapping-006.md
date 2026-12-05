# Loại trừ thuộc tính bằng @Transient và từ khóa transient

Một entity có thể cần dữ liệu phục vụ xử lý trong bộ nhớ nhưng không cần lưu vào cơ sở dữ liệu: nhãn hiển thị, trạng thái tạm của một lần import hoặc kết quả tính toán có thể tạo lại. Jakarta Persistence cung cấp `@Transient` để loại một thuộc tính khỏi mô hình persistent. Java cũng có từ khóa `transient`, nhưng phạm vi của nó không hoàn toàn giống annotation.

Trong chương **Ánh xạ Entity** của Spring Data JPA, bài học này giải thích cách dùng hai cơ chế, tác động của field/property access và cách kiểm chứng bằng một lần lưu rồi tải mới. Ví dụ dùng Java 17 và import jakarta.persistence của Spring Boot 3.

## 1. “Không lưu vào database” là một quyết định riêng

Một giá trị có thể đi qua nhiều cơ chế:

```mermaid
flowchart LR
    E[Thuộc tính của object] --> P[JPA mapping]
    E --> S[Java Object Serialization]
    E --> J[JSON API]
    E --> L[Log và mã ứng dụng]
```

Loại nó khỏi một cơ chế không tự loại khỏi mọi cơ chế khác.

Ví dụ displayLabel không có cột database nhưng vẫn có getter, vẫn được toString sử dụng và có thể được API đưa vào JSON. Ngược lại, một field bị bỏ khỏi JSON vẫn có thể là cột persistent.

Trước khi thêm annotation, xác định mục tiêu:

| Mục tiêu | Cơ chế phù hợp |
|---|---|
| Không thuộc mô hình JPA | jakarta.persistence.Transient tại vị trí access đúng |
| Không tham gia Java serialization mặc định | Từ khóa transient trên field |
| Không xuất qua JSON | DTO hoặc cấu hình/annotation của JSON serializer |
| Không được cập nhật bằng SQL của provider nhưng vẫn đọc từ cột | Mapping cột với chính sách ghi phù hợp |
| Giá trị tính từ SQL | Projection, biểu thức truy vấn hoặc mapping chuyên biệt |

Không xem @Transient như một annotation bảo mật tổng quát.

## 2. @Transient của Jakarta Persistence

Import đúng cho dự án dùng Jakarta:

```java
import jakarta.persistence.Transient;
```

Annotation đánh dấu field hoặc property không persistent. Nó dùng được trong entity, mapped superclass hoặc embeddable theo mô hình access tương ứng. Xem [Jakarta Persistence: Transient](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Transient.html).

Ví dụ field access:

```java
@Transient
private String displayLabel;
```

JPA không coi displayLabel là một persistent attribute để đọc/ghi như một cột hoặc quan hệ.

Không cần dùng kiểu dữ liệu đặc biệt. Một String bình thường vẫn có thể là @Transient, và một object phức tạp không tự được loại trừ chỉ vì provider chưa biết map nó. Nếu object phức tạp thực sự cần lưu, phải chọn mapping thích hợp thay vì đánh dấu @Transient để che lỗi.

### Các import dễ nhầm

- jakarta.persistence.Transient: annotation JPA cho dự án Jakarta.
- javax.persistence.Transient: namespace của các thế hệ JPA cũ.
- org.springframework.data.annotation.Transient: annotation của Spring Data, không nên dùng thay annotation JPA mà provider đang đọc.
- java.beans.Transient: thuộc hệ thống JavaBeans, không phải annotation mapping JPA.

IDE tự import được một tên Transient chưa chứng minh đã chọn đúng loại.

## 3. Từ khóa transient của Java

Từ khóa Java đặt trên field:

```java
private transient String importSource;
```

Trong Java Object Serialization mặc định của lớp Serializable, field transient không được đưa vào tập trạng thái thông thường của object stream. Nó không phải lệnh xóa giá trị khỏi object đang chạy. Xem [Java Language Specification: transient fields](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.3.1.3).

JPA cũng loại các field Java transient khi entity dùng field access. Tuy nhiên, nếu entity dùng property access, JPA nhìn vào property qua getter; một modifier ở backing field không phải cách thay thế an toàn cho @Transient trên property.

Từ khóa chỉ áp dụng cho field, không đặt trên getter như một method modifier.

Nếu ứng dụng không dùng Java serialization, transient vẫn có thể có ý nghĩa đối với field access của JPA, nhưng đừng suy ra mọi thư viện JSON hoặc cache đều áp dụng cùng quy tắc với ObjectOutputStream.

## 4. Bảng so sánh trong điều kiện field access

| Đặc điểm | @Transient trên field | transient trên field |
|---|---|---|
| Là gì? | Annotation JPA | Từ khóa Java |
| Loại khỏi JPA field mapping? | Có | Có |
| Tự loại khỏi Java serialization mặc định? | Không | Có |
| Dùng được trên getter JPA? | Có | Không |
| Tự ẩn khỏi JSON? | Không bảo đảm | Không bảo đảm |
| Giá trị còn tồn tại trong object hiện tại? | Có | Có |
| Tự tính lại khi tải database? | Không | Không |

Bảng về serialization giả định cơ chế mặc định, không có writeObject/readObject hoặc cơ chế tùy biến khác. Một serializer tùy biến có thể chủ động ghi dữ liệu theo quy tắc riêng.

Không cần thêm cả hai chỉ để loại một field khỏi JPA field access. Có thể dùng cả @Transient và transient khi muốn diễn đạt rõ hai yêu cầu, nhưng đội phát triển cần hiểu chúng bảo vệ hai ranh giới khác nhau.

## 5. Access type quyết định vị trí annotation

Khi không khai báo Access rõ ràng, vị trí các mapping như @Id thường quyết định chiến lược access mặc định trong mô hình nhất quán:

- Mapping trên field: field access.
- Mapping trên getter: property access.

Có thể khai báo @Access để làm rõ chiến lược. Xem [Jakarta Persistence: Access](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/access).

### Field access

```java
@Entity
@Access(AccessType.FIELD)
public class Course {
    @Id
    private Long id;

    @Transient
    private String displayLabel;
}
```

Trong ví dụ này, provider đọc trạng thái persistent từ field. Một getter tiện ích không tự trở thành property persistent chỉ vì nó có tên getSomething.

### Property access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Article {

    private Long id;
    private String title;

    protected Article() {
    }

    @Id
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    protected void setTitle(String title) {
        this.title = title;
    }

    @Transient
    public String getDisplayTitle() {
        return "Bài học: " + title;
    }
}
```

Đoạn trên cần các import jakarta.persistence tương ứng. @Transient nằm trên getter vì đó là nơi JPA đọc property trong ví dụ.

Không đặt @Transient trên backing field rồi mặc định nó loại getter khi đang dùng property access. Trộn annotation tùy ý giữa field và getter có thể dẫn tới mapping không xác định hoặc phụ thuộc provider. Khi thật sự cần đổi access cho một thuộc tính, dùng @Access theo quy tắc chuẩn và kiểm chứng.

Tổng quan hai chiến lược có trong [Hibernate ORM: Access strategies](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#access).

## 6. Entity hoàn chỉnh với cả hai cơ chế

Tệp Course.java:

```java
package com.example.course;

import jakarta.persistence.Access;
import jakarta.persistence.AccessType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import java.io.Serializable;

@Entity
@Table(name = "courses")
@Access(AccessType.FIELD)
public class Course implements Serializable {

    private static final long serialVersionUID = 1L;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @Transient
    private String displayLabel;

    private transient String importSource;

    protected Course() {
    }

    public Course(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public String getImportSource() {
        return importSource;
    }

    public void setImportSource(String importSource) {
        this.importSource = importSource;
    }
}
```

Giả định database hỗ trợ chiến lược IDENTITY của ví dụ. Một hệ thống dùng sequence hoặc ID do ứng dụng cấp có thể chọn chiến lược khác mà không thay ý nghĩa của hai thuộc tính bị loại trừ.

Trong mô hình JPA:

- id và title là persistent.
- displayLabel không persistent do @Transient.
- importSource không persistent do Java transient trong field access.
- serialVersionUID là static nên không phải trạng thái persistent của mỗi instance.

Serializable được thêm để minh họa sự khác biệt với Java serialization ở phần sau. Nó không bắt buộc mọi entity đơn giản phải dùng Java object stream trong ứng dụng.

## 7. Quan sát một lần lưu và tải mới

Giả sử:

```java
Course course = new Course("Spring Data JPA");
course.setDisplayLabel("Khóa học nổi bật");
course.setImportSource("demo-import.csv");

entityManager.persist(course);
entityManager.flush();
```

SQL của entity chỉ cần các cột persistent phù hợp. Hai field không persistent không được biến thành cột chỉ vì đã có giá trị trong object.

Sau flush, object course trong bộ nhớ vẫn giữ displayLabel và importSource. Persist không tự xóa các field đó.

Để kiểm tra dữ liệu thực sự được tải lại:

```java
Long id = course.getId();

entityManager.clear();

Course reloaded = entityManager.find(Course.class, id);
```

Với entity đúng như ví dụ, constructor không gán hai field tạm và không có callback tái tạo:

- reloaded.title được đọc từ database.
- reloaded.displayLabel là null.
- reloaded.importSource là null.

Giá trị null đến từ việc tạo instance mới mà không có nguồn khôi phục hai field, không phải một cam kết rằng mọi field @Transient trong mọi ứng dụng luôn null. Field initializer, constructor, callback hoặc mã dịch vụ có thể gán chúng.

## 8. Tránh kiểm tra nhầm persistence context

Một test dễ tạo kết luận sai:

```java
entityManager.persist(course);
entityManager.flush();

Course found = entityManager.find(Course.class, course.getId());
```

Nếu entity vẫn managed trong cùng persistence context, find có thể trả chính instance đang giữ. Thấy displayLabel còn giá trị không chứng minh nó đã được lưu.

Cũng cần hiểu:

- clear tách managed entity khỏi context; nó không null field trên object gốc.
- detach giữ trạng thái Java hiện tại của object đã tách.
- refresh cập nhật trạng thái persistent, không phải API đảm bảo reset mọi field tạm.
- merge xử lý persistent state theo hợp đồng JPA; không dùng nó như cơ chế sao chép toàn bộ dữ liệu tạm giữa object.
- Một @Transient cache có thể còn giá trị cũ nếu mã ứng dụng không quản lý vòng đời đúng.

Entity lifecycle và persistent state được quy định trong [Jakarta Persistence specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1).

## 9. Kiểm thử mapping bằng flush, clear và metamodel

Ví dụ dưới đây giả định:

- Dự án đã có main configuration và entity scan bao gồm package com.example.course.
- Có spring-boot-starter-data-jpa, spring-boot-starter-test và database test phù hợp.
- Nếu dùng H2 cho phòng thực hành, H2 nằm trên test classpath.

Tệp CourseTransientMappingTest.java:

```java
package com.example.course;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.persistence.metamodel.Attribute;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class CourseTransientMappingTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void reloadsOnlyPersistentState() {
        Course original = new Course("Spring Data JPA");
        original.setDisplayLabel("Khóa học nổi bật");
        original.setImportSource("demo-import.csv");

        entityManager.persistAndFlush(original);
        Long id = original.getId();
        entityManager.clear();

        Course reloaded = entityManager.find(Course.class, id);

        assertNotNull(reloaded);
        assertAll(
                () -> assertNotSame(original, reloaded),
                () -> assertEquals("Spring Data JPA", reloaded.getTitle()),
                () -> assertNull(reloaded.getDisplayLabel()),
                () -> assertNull(reloaded.getImportSource()),
                () -> assertEquals(
                        "Khóa học nổi bật",
                        original.getDisplayLabel())
        );
    }

    @Test
    void excludesTemporaryAttributesFromJpaMetamodel() {
        Set<String> attributes = entityManager.getEntityManager()
                .getMetamodel()
                .entity(Course.class)
                .getAttributes()
                .stream()
                .map(Attribute::getName)
                .collect(Collectors.toSet());

        assertAll(
                () -> assertTrue(attributes.contains("id")),
                () -> assertTrue(attributes.contains("title")),
                () -> assertFalse(attributes.contains("displayLabel")),
                () -> assertFalse(attributes.contains("importSource"))
        );
    }
}
```

Test đầu tránh đọc lại cùng managed object. Test thứ hai kiểm tra mô hình JPA thay vì suy luận chỉ từ việc một cột đang tồn tại hay không trong schema cũ.

ManagedType cung cấp các persistent attributes qua metamodel; xem [ManagedType API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/metamodel/ManagedType.html).

@DataJpaTest hỗ trợ test tập trung vào JPA và có cơ chế transaction/database test riêng. Khi kiểm chứng mapping phụ thuộc dialect, chạy thêm trên database mục tiêu; không dùng kết quả H2 để kết luận mọi chi tiết schema production. Xem [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

## 10. @Transient không loại khỏi Java serialization mặc định

Với Course ở mục 6:

- displayLabel có @Transient JPA nhưng là field Java bình thường.
- importSource có modifier transient.

Một test độc lập, không khởi động JPA:

```java
package com.example.course;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import org.junit.jupiter.api.Test;

class CourseSerializationTest {

    @Test
    void distinguishesJpaTransientFromJavaTransient() throws Exception {
        Course original = new Course("Spring Data JPA");
        original.setDisplayLabel("Khóa học nổi bật");
        original.setImportSource("demo-import.csv");

        byte[] bytes;
        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
                ObjectOutputStream output =
                        new ObjectOutputStream(buffer)) {
            output.writeObject(original);
            output.flush();
            bytes = buffer.toByteArray();
        }

        Course copy;
        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            copy = (Course) input.readObject();
        }

        assertEquals("Spring Data JPA", copy.getTitle());
        assertEquals("Khóa học nổi bật", copy.getDisplayLabel());
        assertNull(copy.getImportSource());
    }
}
```

Test dùng đúng object đơn giản và dữ liệu do nó tự tạo. Nó không khuyến khích nhận Java serialization stream từ người dùng hay tuần tự hóa cả graph entity phức tạp qua API.

Quy tắc mặc định về non-static, non-transient field thuộc Java Object Serialization; cơ chế tùy biến có thể thay đổi tập dữ liệu được ghi. Xem [Java Object Serialization specification](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/serial-arch.html#serializable-fields).

## 11. JSON là một hợp đồng khác

Một getter công khai của field @Transient vẫn có thể được JSON serializer phát hiện. Java transient cũng không phải cam kết thống nhất giữa mọi thư viện, visibility configuration và module hỗ trợ Hibernate.

Nếu API không được phép công bố importSource hoặc một giá trị tạm nhạy cảm:

- Thiết kế DTO chỉ chứa các trường được phép.
- Hoặc dùng cấu hình/annotation JSON đúng thư viện và kiểm thử response.
- Không dựa riêng vào @Transient JPA.

Ví dụ Jackson có @JsonIgnore cho quy tắc bỏ một property; đó là chức năng độc lập với mapping database. Xem [Jackson property inclusion annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations#property-inclusion).

Tương tự, @Transient không ngăn Lombok hoặc mã toString, log, debugger hay một mapper reflection đọc giá trị. “Không persistent” không có nghĩa “không nhìn thấy”.

## 12. Không truy vấn JPA bằng thuộc tính đã loại trừ

Nếu displayLabel không nằm trong JPA metamodel, không thể viết JPQL như thể nó là cột:

```java
@Query("select c from Course c where c.displayLabel = :label")
List<Course> findByDisplayLabel(@Param("label") String label);
```

Đây là ví dụ không hợp lệ cho entity đã trình bày.

Một derived query tên findByDisplayLabel cũng không tạo ra cột hoặc tự chạy getter Java để lọc ở database. Tùy cách bootstrap và provider, lỗi có thể xuất hiện khi khởi tạo query hoặc khi thực thi. Đừng chỉ dựa vào việc Java có một getter cùng tên.

Sort hoặc Criteria path tới field không persistent cũng gặp cùng ranh giới. Các query method hoạt động trên mô hình persistent, không phải mọi thuộc tính Java của object. Xem [Spring Data JPA: Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

Nếu cần lọc/sắp xếp theo một giá trị dẫn xuất:

- Viết biểu thức truy vấn từ các persistent attribute.
- Dùng DTO/projection cho kết quả đọc.
- Map một cột hoặc generated value khi phù hợp thiết kế dữ liệu.
- Cân nhắc tính năng provider-specific và chấp nhận giới hạn của nó.

Lọc sau khi tải toàn bộ dữ liệu có thể đúng về Java nhưng sai về phân trang, bộ nhớ và hiệu năng nếu bị dùng như thay thế mặc định.

## 13. Phân biệt với cột chỉ đọc và công thức SQL

Các cấu hình sau không đồng nghĩa với @Transient:

```java
@Column(insertable = false, updatable = false)
private String databaseLabel;
```

databaseLabel vẫn là thuộc tính persistent được map tới cột và có thể được đọc. Hai cờ chỉ điều khiển việc provider đưa cột vào INSERT/UPDATE theo mapping. Xem [Column API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Column.html).

Hibernate @Formula cũng là một lựa chọn khác: giá trị được đọc từ biểu thức SQL do mapping quy định. Nó không phải field bị bỏ hoàn toàn khỏi mô hình persistence. Xem [Hibernate Formula](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Formula.html).

So sánh:

| Cách | Nguồn giá trị | Thuộc JPA/provider mapping? |
|---|---|---|
| @Transient | Mã Java gán hoặc tính | Không phải persistent attribute |
| transient + field access | Mã Java | Không phải persistent field |
| Cột insertable/updatable=false | Cột database | Có |
| @Formula | Biểu thức SQL | Có, theo Hibernate |
| DTO/projection | Truy vấn hoặc mapper | Là mô hình kết quả riêng |

Không thêm @Transient chỉ để ngăn UPDATE một cột mà ứng dụng vẫn cần đọc bằng JPA.

## 14. Giá trị dẫn xuất và cache tạm có thể bị cũ

Giả sử displayLabel được tính một lần từ title. Khi gọi rename, label cũ có thể không còn đúng. JPA không theo dõi quan hệ phụ thuộc giữa hai field để tự tính lại field @Transient.

Ba cách thiết kế:

1. Tính trong getter hoặc method khi cần nếu phép tính rẻ.
2. Invalidate/tính lại cache trong các thao tác thay đổi dữ liệu liên quan.
3. Tạo DTO trong service/query layer cho từng nhu cầu hiển thị.

Nếu dùng @PostLoad để dựng cache, cần nhớ rằng dữ liệu có thể tiếp tục thay đổi sau khi load. Callback tải không thay mọi logic cập nhật hoặc dữ liệu theo người dùng hiện tại.

Một getter “chỉ để hiển thị” mà truy cập quan hệ lazy cũng có thể phát sinh truy vấn hoặc lỗi khi entity đã detached. @Transient không tự làm dữ liệu đầu vào của phép tính được fetch đầy đủ và không giải quyết N+1.

Đối với cờ phụ thuộc request hoặc quyền người dùng, DTO/service context thường rõ ràng hơn lưu tạm vào entity dùng chung trong một persistence context.

## 15. Thay annotation không tự thực hiện migration

Thêm @Transient làm thay đổi mapping, không phải một kế hoạch sửa schema.

Nếu database đã có cột display_label:

- Cột có thể vẫn còn trong schema.
- Dữ liệu cũ không tự biến mất theo một bảo đảm portable.
- Các ứng dụng hoặc truy vấn khác có thể vẫn dùng cột.
- Nếu cột cũ NOT NULL và không có default phù hợp, INSERT mới bỏ cột có thể lỗi.
- Bỏ cột cần được quyết định và triển khai bằng migration phù hợp.

Đừng dùng việc “không thấy cột trong schema mới” làm bằng chứng duy nhất cho mapping. Với schema cũ, kiểm tra JPA metamodel và hành vi SQL.

Cũng không thêm lại mapping chỉ để tránh một lỗi constraint mà chưa hiểu quy trình migration.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách nhận diện |
|---|---|
| Không có @Column nên tưởng field không lưu | Basic attribute vẫn có thể được map theo mặc định |
| Import nhầm Transient | Provider không nhận ý định mapping |
| Đặt annotation sai phía access | Mapping phụ thuộc provider hoặc lỗi cấu hình |
| Backing field transient trong property access | Getter vẫn có thể thuộc mô hình persistent |
| Save rồi find cùng context | Đọc lại cùng object, tưởng field tạm đã lưu |
| Thấy field tạm còn giá trị sau clear | clear không xóa state object gốc |
| Dùng @Transient để ẩn JSON | Dữ liệu vẫn có thể xuất qua getter |
| Query/sort trên displayLabel | Không có persistent path tương ứng |
| Dùng trong equals/hashCode | Danh tính/equality có thể thay đổi sau reload hoặc theo request |
| Cache tạm không invalidate | Giá trị dẫn xuất lỗi thời |
| Thêm @Transient rồi quên migration | Constraint hoặc ứng dụng khác không còn tương thích |
| Dùng để che mapping của dữ liệu cần lưu | Mất dữ liệu sau tải mới |

Không phải mọi field tiện ích đều nên nằm trong entity. Nếu nó làm entity chứa request state, kết quả API và persistence state lẫn lộn, hãy xem xét tách mô hình.

## 17. Quy trình lựa chọn

1. Dữ liệu có cần tồn tại sau restart hoặc được database truy vấn không?
2. Nếu có, chọn mapping/schema phù hợp.
3. Nếu không, dữ liệu có thật sự thuộc hành vi entity hay chỉ là nhu cầu trình bày/request?
4. Xác định field access hay property access.
5. Dùng @Transient đúng vị trí để thể hiện ý định JPA.
6. Chỉ dùng thêm transient khi có yêu cầu tương ứng về Java serialization hoặc lựa chọn field access rõ ràng.
7. Kiểm tra JSON/log/mapper như các hợp đồng riêng.
8. Kiểm tra flush-clear-load mới và metamodel.
9. Review query, sort, equality và schema migration bị ảnh hưởng.

Không suy từ “không có cột” sang “không có tác động”. Một field tạm vẫn có thể làm thay đổi logic ứng dụng, cache, response hoặc cách object được so sánh.

## 18. Bài thực hành

1. Tạo Course theo ví dụ và lưu cả title lẫn hai giá trị tạm trong object.
2. Flush rồi find khi chưa clear, kiểm tra có nhận cùng instance không.
3. Clear rồi tải lại, so sánh persistent state và hai field tạm.
4. Kiểm tra JPA metamodel không chứa các field bị loại.
5. Chạy test Java serialization để phân biệt annotation và keyword.
6. Viết một entity property access có getter dẫn xuất được @Transient.
7. Thử viết JPQL tới field không persistent và giải thích lỗi.
8. Thiết kế DTO chỉ chứa dữ liệu được phép trả cho API.
9. Nếu đã có cột cũ trong schema, lập phương án migration thay vì giả định annotation tự xóa cột.

Các đoạn test trong bài là hướng dẫn để thực hiện trong dự án học, không phải tuyên bố đã được chạy trên môi trường của người đọc.

Cần trả lời được:

- Vì sao @Transient và transient không đồng nghĩa ở mọi cơ chế?
- Vì sao access type quyết định vị trí annotation?
- Vì sao giá trị tạm vẫn tồn tại trong object sau persist?
- Vì sao clear cần thiết khi chứng minh dữ liệu không được lưu?
- Vì sao @Transient không bảo vệ JSON hoặc log?
- Vì sao derived query không tự gọi getter Java tại database?
- Vì sao cột chỉ đọc vẫn khác field không persistent?
- Khi nào nên dùng DTO thay vì thêm state tạm vào entity?

Loại trừ thuộc tính đúng cách cần xác định rõ ranh giới JPA, Java serialization và mô hình API. Với Spring Data JPA, @Transient diễn đạt ý định persistence, còn từ khóa transient mang thêm ngữ nghĩa của Java; access type và kiểm chứng tải mới quyết định việc dùng chúng có đúng như mong đợi hay không.
