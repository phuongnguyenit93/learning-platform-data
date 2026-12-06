# Cấu hình batch size, order_inserts và order_updates trong Hibernate

Khi nhập hàng nghìn khóa học, mỗi entity vẫn có thể cần một câu INSERT riêng. Hibernate JDBC batching giúp gom những lần thực thi có cùng cấu trúc SQL để driver xử lý theo nhóm, giảm chi phí giao tiếp với database.

Ba cấu hình thường đi cùng nhau là `hibernate.jdbc.batch_size`, `hibernate.order_inserts` và `hibernate.order_updates`. Chúng chỉ có hiệu quả khi cách sinh ID, phạm vi transaction, thời điểm flush và cấu trúc câu lệnh cho phép gom nhóm.

Bài học dùng Spring Boot 3, Spring Data JPA, Java 17 và Hibernate ORM 6.6. Ví dụ entity dùng sequence của PostgreSQL; cần điều chỉnh chiến lược ID theo hệ quản trị thực tế. Các giá trị batch size là điểm thử nghiệm, không phải kết quả benchmark cho mọi ứng dụng.

## 1. JDBC batching là gì?

Ví dụ nhiều lần thực thi cùng một prepared statement:

```sql
insert into courses (category, title, version, id)
values (?, ?, ?, ?);
```

Mỗi khóa học có bộ tham số khác nhau. Driver có thể nhận nhiều bộ tham số trong một JDBC batch thay vì mỗi lần đều thực hiện như một thao tác độc lập.

```text
Không batching:
INSERT tham số 1 -> thực thi
INSERT tham số 2 -> thực thi
INSERT tham số 3 -> thực thi

Có batching:
INSERT cùng SQL
    + tham số 1
    + tham số 2
    + tham số 3
    -> thực thi batch
```

Điều này không nhất thiết biến thành một chuỗi SQL duy nhất chứa nhiều VALUES. Driver có thể tối ưu cách gửi theo cơ chế riêng. Đừng đồng nhất cách Hibernate gom JDBC statements với một định dạng SQL bắt buộc.

Database vẫn phải kiểm tra constraint, cập nhật index và ghi dữ liệu cho các hàng. Batching giảm một phần chi phí giao tiếp và thực thi, không xóa công việc ghi tại database.

## 2. Phân biệt ba khái niệm dễ bị gọi chung là batch

| Khái niệm | Ví dụ | Điều nó kiểm soát |
| --- | --- | --- |
| JDBC batch size | `hibernate.jdbc.batch_size = 50` | Giới hạn nhóm statement tương thích gửi cho driver |
| Khoảng flush/clear | Sau 200 entity | Khi đồng bộ thay đổi và giải phóng persistence context |
| Kích thước transaction | Một file hoặc 5.000 dòng | Phạm vi commit/rollback |

Ba số này không cần bằng nhau.

Ví dụ, flush sau 200 entity với JDBC batch size 50 có thể tạo nhiều JDBC batch trong một lần flush. Nếu toàn method nằm trong một transaction, các nhóm đã flush vẫn chưa commit riêng.

```text
Một transaction
    |
    +-- 200 entity -> flush -> nhiều JDBC batch -> clear
    +-- 200 entity -> flush -> nhiều JDBC batch -> clear
    +-- phần còn lại -> flush
    |
Commit toàn transaction
```

Một lỗi cuối transaction vẫn có thể rollback các thay đổi đã được gửi ở những lần flush trước.

## 3. Cấu hình trong Spring Boot

Cấu hình khởi đầu để đo trên workload ghi:

```yaml
spring:
  jpa:
    properties:
      hibernate.jdbc.batch_size: 50
      hibernate.order_inserts: true
      hibernate.order_updates: true
```

Dạng properties tương đương:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Tên property dưới `spring.jpa.properties` phải đúng với tên Hibernate mong đợi. Không đổi `batch_size` thành `batchSize` hoặc `batch-size` rồi kỳ vọng relaxed binding sửa giúp. Spring Boot chuyển các property này cho JPA provider sau khi bỏ prefix. [Spring Boot: Configure JPA Properties](https://docs.spring.io/spring-boot/how-to/data-access.html#howto.data-access.configure-jpa-properties).

Các tên cấu hình chính xác cũng có trong constants của Hibernate 6.6. [Hibernate Constant Field Values](https://docs.hibernate.org/orm/6.6/javadocs/constant-values.html).

Nếu ứng dụng tự tạo nhiều EntityManagerFactory, phải bảo đảm property được truyền tới đúng factory. Một cấu hình trong application.yml không tự chứng minh mọi persistence unit đã nhận nó.

## 4. batch_size: giới hạn nhóm tương thích

`hibernate.jdbc.batch_size` là số statement tối đa trong một JDBC batch. Giá trị dương bật batching; 0 hoặc giá trị âm tắt cơ chế này theo hướng dẫn Hibernate.

Batch size 50 không có nghĩa:

- Mọi batch chắc chắn đủ 50 phần tử.
- Cứ 50 entity là commit.
- Một entity luôn tạo đúng một SQL.
- Mọi SQL khác cấu trúc được gom chung.
- Một query bulk UPDATE sẽ được chia thành 50 hàng mỗi nhóm.

Hibernate 6.6 mặc định không bật JDBC batching bằng một batch size dương. [Hibernate BatchSettings](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/BatchSettings.html).

### Ví dụ tính số nhóm trong điều kiện lý tưởng

Giả sử 120 INSERT tương thích, không có thao tác xen giữa làm ngắt batch và chỉ flush ở thời điểm phù hợp:

```text
batch_size = 50
Nhóm có thể là: 50 + 50 + 20
```

Đây là cách suy nghĩ về giới hạn, không phải công thức số round trip của toàn transaction. Vẫn có thể có câu lấy sequence, các thao tác quan hệ, query kiểm tra hoặc statement khác.

Nếu chỉ có 10 entity trong mỗi transaction, tăng batch size từ 50 lên 500 không tạo ra 500 tham số để gom. Giới hạn cao chỉ hữu ích khi workload thực sự có nhóm tương thích đủ lớn.

## 5. order_inserts: tăng cơ hội gom INSERT

Giả sử ứng dụng persist xen kẽ hai loại entity độc lập:

```text
Course A
Tag A
Course B
Tag B
Course C
Tag C
```

Nếu các action thực thi xen kẽ, SQL của Course và Tag khác nhau khiến việc tạo nhóm lớn khó hơn.

`hibernate.order_inserts=true` cho phép Hibernate sắp xếp các insert action để tăng cơ hội thực thi các statement tương thích gần nhau. Hibernate vẫn phải xử lý dependency giữa entity; không phải tùy ý đổi mọi INSERT bất chấp khóa ngoại.

Hình dung đơn giản cho các entity độc lập:

```text
Nhóm INSERT Course
Nhóm INSERT Tag
```

Điều kiện để cấu hình có ích là phải có insert action cùng nằm trong phạm vi xử lý của Hibernate. Nếu flush ngay sau từng persist, những INSERT tương lai chưa có trong hàng đợi để sắp xếp cùng nhau.

Nếu workload chỉ insert một loại entity với cùng SQL, thứ tự đã thuận lợi. Bật order_inserts có thể không đem lại cải thiện đáng kể, trong khi vẫn có chi phí sắp xếp.

Không dựa vào thứ tự persist ở Java như một thứ tự INSERT mà nghiệp vụ bên ngoài bắt buộc phải quan sát. Hành vi ghi thực tế còn phụ thuộc flush và action ordering.

## 6. order_updates: gom UPDATE và giảm sự khác biệt thứ tự ghi

`hibernate.order_updates=true` giúp sắp xếp update action theo loại entity và khóa chính. Điều này tăng cơ hội batching và có thể giảm deadlock khi các transaction cập nhật cùng tập hàng theo thứ tự khác nhau.

Ví dụ:

```text
Transaction A sửa ID: 10, 20, 30
Transaction B sửa ID: 30, 20, 10
```

Một thứ tự ghi thống nhất có thể giảm một nguồn xung đột. Nhưng cấu hình này không loại bỏ mọi deadlock: các transaction còn có thể khóa bảng khác, cập nhật quan hệ khác hoặc thực hiện SQL ngoài hàng đợi Hibernate.

Hibernate cũng ghi rõ order_inserts và order_updates có chi phí; cần đo trước/sau trên workload thật. [Hibernate ORM 6.6: JDBC Batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch).

Order_updates không giúp gom những UPDATE đã thực thi và commit riêng trước đó. Nó chỉ có thể sắp xếp các action đang thuộc phạm vi Hibernate có thể xử lý chung.

## 7. Điều kiện quan trọng: chiến lược sinh ID

Một nguyên nhân phổ biến khiến batch insert không xuất hiện là:

```java
@GeneratedValue(strategy = GenerationType.IDENTITY)
```

Trong Hibernate 6.6, identity generator làm insert batching ở mức JDBC bị vô hiệu hóa cho các entity đó. Hibernate cần thực hiện INSERT để lấy ID theo cơ chế identity, nên việc chỉ thêm batch_size không giải quyết được.

Giới hạn này nói về INSERT của entity dùng identity; không có nghĩa mọi UPDATE trong ứng dụng cũng bị tắt batching.

Với database hỗ trợ sequence, có thể dùng sequence allocation phù hợp. Nhưng không đổi chiến lược ID trong hệ thống đang chạy chỉ để thử hiệu năng: mapping, schema, migration và dữ liệu hiện có phải tương thích.

### allocationSize khác batch_size

| Cấu hình | Vai trò |
| --- | --- |
| `allocationSize = 50` | Cách cấp phát ID từ sequence cho generator |
| `hibernate.jdbc.batch_size = 50` | Cách gom statement ghi qua JDBC |

Cả hai cùng bằng 50 trong ví dụ để dễ theo dõi, nhưng không phải cùng cơ chế. Tối ưu lấy ID không tự bật batching; bật batching cũng không tự sửa mapping sequence.

## 8. Entity dùng sequence để thực hành

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "course_id_generator"
    )
    @SequenceGenerator(
        name = "course_id_generator",
        sequenceName = "course_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    @Column(nullable = false, length = 100)
    private String category;

    protected Course() {
    }

    public Course(String title, String category) {
        rename(title);

        if (category == null || category.isBlank()) {
            throw new IllegalArgumentException(
                "Category không được rỗng"
            );
        }

        this.category = category;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public void rename(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "Tiêu đề không được rỗng"
            );
        }

        this.title = title;
    }
}
```

Với một schema PostgreSQL mới dành cho ví dụ, sequence và bảng tương ứng có thể được tạo bằng migration:

```sql
create sequence course_seq
    start with 1
    increment by 50;

create table courses (
    id bigint primary key,
    version bigint not null,
    title varchar(200) not null,
    category varchar(100) not null
);
```

Sequence increment và mapping allocation cần tương thích với generator/optimizer sử dụng. Nếu schema đã có dữ liệu, migration phải dựa trên trạng thái thật; không chạy lại đoạn tạo/reset sequence như một thao tác thay thế migration.

Ví dụ này không dùng identity để việc quan sát batch insert không bị giới hạn bởi chiến lược ID đó.

## 9. Import với flush/clear định kỳ

Dữ liệu đầu vào:

```java
package com.example.learning;

public record CourseInput(
    String title,
    String category
) {
}
```

Service ghi entity mới:

```java
package com.example.learning;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseImportService {

    private static final int FLUSH_WINDOW = 200;

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public long importCourses(
            Iterable<CourseInput> rows) {

        long processed = 0;

        for (CourseInput row : rows) {
            Course course = new Course(
                row.title(),
                row.category()
            );

            entityManager.persist(course);

            processed++;

            if (processed % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (processed % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return processed;
    }
}
```

Các kiểu public được đặt trong tệp riêng cùng package. Service phải được gọi qua Spring bean để transaction advice áp dụng.

Code dùng persist vì đầu vào ở đây là entity mới. Không cần merge entity đã biết chắc là mới; merge có thể mang thêm công việc tùy cách phát hiện trạng thái và mapping.

Khoảng flush là 200, trong khi JDBC batch size là 50. Như vậy, một cửa sổ có thể cung cấp đủ nhiều statement tương thích cho nhiều batch.

### flush trước clear

`flush` đồng bộ thay đổi đang chờ tới database. `clear` làm các entity đang managed trở thành detached và giảm lượng trạng thái giữ trong persistence context.

Nếu clear trước khi flush, các thay đổi chưa được đồng bộ có thể bị mất khỏi đơn vị công việc JPA. Không dùng clear như một cách thay cho flush.

### Clear không giải phóng mọi bộ nhớ của ứng dụng

Nếu người gọi đã tải toàn bộ file vào List, danh sách đầu vào vẫn tồn tại. Nếu một collection khác giữ tham chiếu tới tất cả entity, clear không xóa collection đó.

`Iterable` cho phép thiết kế nguồn đầu vào đọc dần nhưng không tự bảo đảm nguồn đó lazy. Cần xem toàn bộ pipeline nhập dữ liệu, không chỉ persistence context.

### Một transaction vẫn là một transaction

Dù đã flush nhiều lần, ví dụ chỉ có một transaction bao trùm method. Với quy tắc rollback phù hợp, lỗi ở cuối có thể hủy các phần đã flush.

Nếu muốn commit mỗi nhóm, cần một thiết kế transaction theo chunk riêng. Đó là thay đổi hợp đồng: các nhóm trước có thể đã commit khi nhóm sau thất bại.

## 10. Batching khi cập nhật entity managed

Để cập nhật nhiều entity, nên đọc một nhóm trước, sửa chúng rồi flush, thay vì query và flush từng hàng.

Ví dụ một service method xử lý một nhóm tối đa 500 ID:

```java
@Transactional
public int renameGroup(
        java.util.List<Long> ids,
        String prefix) {

    if (ids.isEmpty()) {
        return 0;
    }

    if (ids.size() > 500) {
        throw new IllegalArgumentException(
            "Nhóm cập nhật không được quá 500 ID"
        );
    }

    java.util.List<Course> courses =
        entityManager.createQuery("""
            select c
            from Course c
            where c.id in :ids
            order by c.id
            """, Course.class)
            .setParameter("ids", ids)
            .getResultList();

    for (Course course : courses) {
        course.rename(prefix + course.getId());
    }

    entityManager.flush();
    entityManager.clear();

    return courses.size();
}
```

Đoạn này được đặt trong một service có EntityManager được inject như phần trước. Input null và giới hạn độ dài prefix cần được kiểm tra theo hợp đồng API thực tế.

Entity được tải trong transaction nên dirty checking nhận biết thay đổi. Không cần gọi save cho từng phần tử chỉ để phát sinh UPDATE.

Câu SELECT chạy trước vòng sửa giúp tránh việc lặp đi lặp lại một query lên cùng bảng giữa các thay đổi đang chờ. Query xen giữa có thể kích hoạt auto-flush và làm những nhóm ghi nhỏ đi.

Số 500 là giới hạn của nhóm nghiệp vụ trong ví dụ, không phải batch_size. Cần đo và điều chỉnh theo lượng dữ liệu, kích thước entity và database.

## 11. Vì sao saveAll chưa chứng minh batching?

`saveAll` thuận tiện để lưu nhiều entity, nhưng không có nghĩa nó luôn chuyển thành một INSERT nhiều hàng hoặc tự bật JDBC batching.

Để các thao tác do saveAll tạo ra có thể được batch, vẫn cần:

- Batch size dương trên đúng EntityManagerFactory.
- ID generator phù hợp với insert batching.
- Statement có cấu trúc tương thích.
- Transaction và flush không chia nhỏ quá mức.
- Driver hỗ trợ hành vi cần dùng.

Cách phát hiện entity mới cũng ảnh hưởng: nếu mỗi phần tử đi qua merge và kéo theo SELECT, số công việc thực tế khác với vòng persist cho entity mới.

`saveAllAndFlush` có thể flush sau nhóm được lưu. Nhưng gọi nó với nhóm một phần tử trong mỗi vòng lặp vẫn không tạo điều kiện tốt cho batch lớn.

Không dùng tên method chứa “All” như một bằng chứng hiệu năng. Bằng chứng cần đến từ việc thực thi JDBC và đo workload.

## 12. Batching khác với bulk JPQL/SQL

So sánh:

```java
for (Course course : courses) {
    course.rename("Tên mới");
}
```

và:

```jpql
update Course c
set c.title = :title
where c.category = :category
```

| Cách làm | Cơ chế |
| --- | --- |
| Sửa nhiều entity managed | Nhiều UPDATE của entity, có thể gom JDBC batch |
| Một bulk UPDATE | Một câu thay đổi tập dữ liệu trực tiếp theo điều kiện |
| Native multi-row INSERT | Một cách diễn đạt SQL phụ thuộc database/driver |

Batch_size không tự chia một bulk UPDATE thành từng nhóm 50 hàng. Bulk operation cũng không có cùng hành vi persistence context, callback và optimistic locking như sửa từng entity.

Nếu nghiệp vụ chỉ cần một phép cập nhật tập hợp, bulk query có thể phù hợp hơn. Nếu cần hành vi domain hoặc lifecycle của từng entity, batching giữ mô hình entity trong khi giảm một phần chi phí ghi.

Chọn cơ chế theo tính đúng trước, rồi tối ưu cách thực thi.

## 13. Versioned updates và kết quả từ JDBC driver

Entity trong bài có `@Version`. Khi UPDATE từng entity qua Hibernate, version giúp phát hiện bản dữ liệu cũ.

Đối với batch của entity có version, Hibernate cần thông tin row count phù hợp từ driver để kiểm tra optimistic locking. Trong Hibernate 6.6, `hibernate.jdbc.batch_versioned_data` điều khiển việc đưa dữ liệu có version vào batching; mặc định thường là true nhưng có thể khác theo dialect.

Nếu driver trả row count không đúng khi executeBatch, cần xem xét cấu hình này theo tài liệu driver/Hibernate thay vì tắt kiểm soát version để làm batch “chạy nhanh”. [Hibernate BatchSettings: BATCH_VERSIONED_DATA](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/BatchSettings.html).

Ví dụ một cấu hình chỉ nên dùng khi có lý do về khả năng của driver:

```properties
spring.jpa.properties.hibernate.jdbc.batch_versioned_data=false
```

Nó không phải cấu hình mặc định cần thêm vào mọi ứng dụng và không phải cách sửa xung đột nghiệp vụ. Khi nâng Hibernate hoặc driver, cần kiểm chứng lại hành vi versioned batching với đúng phiên bản.

## 14. Những nguyên nhân làm batch nhỏ hoặc không xuất hiện

| Nguyên nhân | Cách kiểm tra |
| --- | --- |
| Property sai tên hoặc không tới đúng factory | Kiểm tra cấu hình thực tế của persistence unit |
| Entity dùng IDENTITY | Xem mapping ID và giới hạn insert batching |
| Mỗi entity có transaction riêng | Xem service entry point và transaction propagation |
| Flush sau từng phần tử | Tăng phạm vi tích lũy có kiểm soát |
| Query xen giữa gây auto-flush | Đọc theo nhóm rồi sửa/ghi theo nhóm |
| Nhiều cấu trúc SQL khác nhau | Xem entity type, dynamic insert/update và mapping |
| Chỉ có rất ít thao tác ghi | Không có đủ statement để lấp batch lớn |
| Driver hoặc mapping có giới hạn | Kiểm tra tài liệu và bằng chứng JDBC |
| Chỉ bật batch fetching cho quan hệ | Đang cấu hình cơ chế đọc khác với JDBC write batching |

`hibernate.default_batch_fetch_size` và `@BatchSize` phục vụ batch fetching khi đọc association/entity. Chúng không thay cho `hibernate.jdbc.batch_size` để gom INSERT/UPDATE.

Nếu dùng `@DynamicUpdate`, các tập cột thay đổi khác nhau có thể tạo nhiều dạng UPDATE. Việc giảm cột trong một statement cần được cân nhắc cùng khả năng gom các statement tương thích.

Order_inserts/order_updates không thể biến SQL khác cấu trúc thành cùng một prepared statement.

## 15. Quan sát batching bằng bằng chứng phù hợp

### Đừng chỉ đếm dòng log SQL

Hibernate có thể vẫn log từng INSERT/UPDATE dù JDBC batching đang hoạt động. Thấy 1.000 dòng INSERT không đủ để kết luận đã có 1.000 lượt thực thi riêng biệt qua mạng.

Ngược lại, log trông gọn không chứng minh driver đã gửi batch. Cần quan sát đúng lớp.

### Bật thống kê trong môi trường đo

Một cấu hình hỗ trợ chẩn đoán:

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true

logging:
  level:
    org.hibernate.engine.internal.StatisticalLoggingSessionEventListener: DEBUG
```

Session metrics có thông tin riêng về thực thi statement và JDBC batch. Định dạng log phụ thuộc phiên bản; điều cần tìm là số/thời gian batch được thực thi, không chỉ số entity insert.

Hibernate có listener thống kê sự kiện executeBatch riêng với executeStatement. [StatisticalLoggingSessionEventListener](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/engine/internal/StatisticalLoggingSessionEventListener.html).

Thống kê có overhead và log có thể lớn. Dùng cấu hình này theo nhu cầu quan sát, đặc biệt khi so sánh nhiều biến thể; không để logging quá chi tiết làm sai kết quả benchmark.

### Công cụ ở lớp datasource/driver

Một công cụ quan sát datasource có thể cho biết addBatch/executeBatch và số bộ tham số. Chỉ chọn công cụ sau khi biết thông tin cần đo; log SQL đơn thuần ở trước lớp JDBC không nhất thiết cung cấp được nó.

Nếu driver có tùy chọn rewrite batch, đó là một lớp tối ưu riêng. Xác minh Hibernate đã batch trước, rồi mới đánh giá tùy chọn driver theo tài liệu chính thức.

## 16. Ghi đè batch size cho một Session

Hibernate cho phép điều chỉnh ở mức Session:

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(25);
```

Thực hiện trong phạm vi EntityManager/transaction đang sử dụng. Giá trị này ghi đè batch size cấp factory cho Session đó. [SharedSessionContract: setJdbcBatchSize](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/SharedSessionContract.html#setJdbcBatchSize(java.lang.Integer)).

Nó không tự thay order_inserts, order_updates hoặc kích thước transaction. Nếu Session được dùng cho các công việc tiếp theo, phải quản lý việc ghi đè theo phạm vi rõ ràng.

Đây là API Hibernate, không phải API JPA thuần. Không tự đóng Session/EntityManager được Spring inject chỉ vì đã unwrap để thay một thuộc tính.

## 17. Đo trước khi chọn giá trị

Một ma trận đo đơn giản:

| Biến thể | batch_size | order_inserts | order_updates |
| --- | --- | --- | --- |
| Baseline | 0 | false | false |
| Bật batching | 50 | false | false |
| Thêm ordering | 50 | true | true |
| So kích thước nhỏ hơn | 25 | true | true |
| So kích thước khác | 100 | true | true |

Giá trị 100 là một điểm khảo sát, không phải khuyến nghị tăng vô hạn. Có thể bắt đầu với 10, 25 hoặc 50 rồi điều chỉnh dựa trên kết quả.

Giữ các yếu tố sau tương đương khi đo:

- Database, driver và schema.
- Số lượng hàng, độ rộng dữ liệu và quan hệ.
- Chiến lược ID.
- Phạm vi transaction và khoảng flush/clear.
- Trạng thái cache và giai đoạn warm-up.
- Mức logging.
- Số tác vụ chạy đồng thời.

Quan sát nhiều chỉ số thay vì chỉ thời gian tổng:

| Chỉ số | Điều nó giúp giải thích |
| --- | --- |
| Throughput | Số hàng xử lý trong thời gian |
| Thời gian flush/commit | Công việc tại lúc đồng bộ và hoàn tất |
| JDBC batch executions | Batching có thực sự được dùng |
| Prepared statements | Cấu trúc statement và công việc chuẩn bị |
| Bộ nhớ/GC | Chi phí entity và đầu vào |
| Connection chờ | Tác động lên pool |
| Lock wait/deadlock | Tác động đồng thời |
| Số lỗi/version conflict | Tính đúng dưới cạnh tranh |

Một workload chỉ gồm Course INSERT đã có cùng SQL có thể không cho thấy giá trị của ordering. Muốn đánh giá order_inserts, bổ sung biến thể ghi xen kẽ các entity phù hợp; muốn đánh giá order_updates, có workload cập nhật thực tế.

Đừng suy từ benchmark cục bộ với database nhúng rằng cấu hình đó tối ưu cho database vận hành.

## 18. Lỗi trong một batch và phạm vi rollback

Lỗi constraint có thể chỉ xuất hiện khi flush/executeBatch thay vì tại dòng persist tương ứng. Việc xác định bản ghi gây lỗi có thể khó hơn một lệnh ghi đơn lẻ.

Nếu một batch thất bại, không catch rồi tiếp tục sử dụng cùng persistence context/transaction như chưa có lỗi. Transaction có thể đã bị đánh dấu rollback-only và trạng thái entity không còn phù hợp để tiếp tục.

Thiết kế import cần chọn rõ:

| Hợp đồng | Hệ quả |
| --- | --- |
| Toàn file cùng thành công hoặc thất bại | Một transaction phù hợp; có thể rollback công việc lớn |
| Commit theo nhóm | Các nhóm trước có thể đã lưu khi nhóm sau lỗi |
| Bỏ qua từng dòng lỗi | Cần cơ chế transaction, ghi nhận lỗi và retry rõ ràng |

Batch size không quyết định chính sách này. Cũng không dùng batch size lớn để thay cho cơ chế checkpoint hoặc idempotency của job.

## 19. Quy trình áp dụng

1. Xác nhận workload cần ghi entity theo lô, không phải chỉ cần một bulk query.
2. Kiểm tra ID generator và mapping.
3. Đặt batch_size dương bằng đúng property.
4. Xác định transaction và khoảng flush/clear.
5. Thử ordering trên loại thao tác phù hợp.
6. Xem cấu trúc SQL và các query xen giữa.
7. Quan sát executeBatch bằng metrics hoặc công cụ JDBC.
8. Đo hiệu năng và bộ nhớ với logging được kiểm soát.
9. Kiểm chứng constraint, version và rollback.
10. Chọn cấu hình theo dữ liệu đo, ghi rõ phiên bản Hibernate/driver liên quan.

## 20. Bài thực hành

1. Tạo entity sequence và schema của ví dụ, nhập một tập dữ liệu đủ nhiều để có nhiều batch.
2. Đo baseline batch_size bằng 0 rồi so với 25 và 50.
3. Giữ batch_size bằng 50, thay khoảng flush từ mỗi hàng sang 200 hàng, giải thích sự khác biệt.
4. Chuyển sang IDENTITY trong một biến thể riêng và kiểm tra batch insert.
5. Thử workload ghi xen kẽ hai entity để quan sát order_inserts.
6. Cập nhật nhiều entity managed và kiểm tra order_updates cùng version.
7. Gây một lỗi constraint sau vài lần flush, xác minh database sau rollback.
8. Giải thích vì sao saveAll, log nhiều INSERT và allocationSize bằng 50 đều chưa đủ chứng minh batching đã xảy ra.

Sau bài thực hành, bạn cần phân biệt được cấu hình cho phép batch, điều kiện thực tế tạo batch và bằng chứng cho thấy batch được driver thực thi.
