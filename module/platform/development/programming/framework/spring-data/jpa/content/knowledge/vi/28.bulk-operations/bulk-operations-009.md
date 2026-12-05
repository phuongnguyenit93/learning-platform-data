# Tác động của IDENTITY và SEQUENCE đến khả năng batching

Hai entity có cùng số cột và cùng cấu hình JDBC batch size vẫn có thể có hành vi insert rất khác nhau nếu dùng chiến lược sinh ID khác nhau. Trong Hibernate ORM 6.6, `IDENTITY` làm Hibernate không thực hiện JDBC insert batching cho entity đó, còn `SEQUENCE` có thể tạo điều kiện để trì hoãn và gom INSERT.

Nguyên nhân nằm ở thời điểm Hibernate có được khóa chính: cần INSERT trước để nhận ID, hay có thể lấy ID trước rồi đưa INSERT vào hàng đợi.

Bài học dùng Java 17, Spring Boot 3, Spring Data JPA và Hibernate ORM 6.6. Các ví dụ schema dùng PostgreSQL để so sánh hai chiến lược trên cùng một hệ quản trị. Những kết luận về giới hạn batching được đặt trong phạm vi phiên bản Hibernate này, không phải một định luật cho mọi ORM hoặc mọi API JDBC.

## 1. Câu hỏi quyết định: khi nào có ID?

Một entity mới có thể đi qua các bước:

```text
Tạo object
    |
Đưa vào persistence context
    |
Xác định ID
    |
Thực hiện INSERT
    |
Commit transaction
```

Tùy chiến lược, bước xác định ID có thể đứng trước hoặc gắn với INSERT.

| Chiến lược | Nguồn ID theo mapping | Quan hệ với INSERT |
| --- | --- | --- |
| `IDENTITY` | Cột identity do database tạo | ID được lấy thông qua INSERT |
| `SEQUENCE` | Database sequence | Có thể lấy/cấp ID trước INSERT |
| `AUTO` | Provider và database quyết định | Không được suy ra chỉ từ tên AUTO |

Có ID không đồng nghĩa đã commit. Đặc biệt, với sequence, object có thể đã có ID trong khi INSERT còn đang chờ flush.

## 2. Vì sao thời điểm có ID ảnh hưởng batching?

JDBC batching cần nhiều lần thực thi tương thích cùng được tích lũy trước lúc driver thực hiện nhóm.

Với các INSERT cùng cấu trúc:

```sql
insert into sequence_courses (title, version, id)
values (?, ?, ?);
```

Hibernate có thể chuẩn bị nhiều bộ tham số, mỗi bộ đã có ID riêng:

```text
(title A, version 0, id A)
(title B, version 0, id B)
(title C, version 0, id C)
                |
                v
         JDBC executeBatch
```

Nếu phải thực hiện INSERT để biết ID của từng entity ngay trong luồng persist, cơ hội trì hoãn các INSERT đó để gom nhóm bị hạn chế.

Điểm cần phân biệt là **khả năng driver/database hỗ trợ sinh khóa** và **cách Hibernate 6.6 triển khai generator**. Không thể suy từ việc JDBC có generated keys rằng Hibernate sẽ batch mọi insert dùng IDENTITY.

## 3. IDENTITY: ID gắn với thao tác INSERT

Mapping:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Trong luồng persist thông thường với transaction, Hibernate cần thực hiện INSERT để nhận ID do database sinh.

Hình dung:

```text
persist entity A
    -> INSERT A
    -> nhận ID A

persist entity B
    -> INSERT B
    -> nhận ID B

persist entity C
    -> INSERT C
    -> nhận ID C
```

Hibernate có thể dùng generated keys hoặc cơ chế phù hợp với dialect để nhận ID. Cách SQL trả khóa phụ thuộc driver/database, không nhất thiết giống nhau trên mọi môi trường.

Trong Hibernate 6.6, JDBC insert batching bị vô hiệu hóa đối với entity sử dụng identity generator. Bật `hibernate.jdbc.batch_size` hoặc `hibernate.order_inserts` không tự gỡ giới hạn này. [Hibernate ORM 6.6: Batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch).

### Giới hạn này không có nghĩa gì?

Nó không có nghĩa:

- IDENTITY không thể ghi nhiều hàng bằng bất kỳ API nào.
- Database đó không có khả năng thực hiện insert nhiều hàng.
- Mọi UPDATE trong ứng dụng đều không thể batch.
- Identity table luôn chậm hơn sequence table trong mọi workload.

Đây là giới hạn của đường insert entity dùng IDENTITY trong Hibernate đang xét. JDBC trực tiếp, câu SQL multi-row hoặc một ORM khác là những cơ chế khác.

## 4. SEQUENCE: lấy ID trước, INSERT có thể chờ flush

Mapping sequence tường minh:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "sequence_course_generator"
)
@SequenceGenerator(
    name = "sequence_course_generator",
    sequenceName = "sequence_course_seq",
    allocationSize = 50
)
private Long id;
```

Hibernate sử dụng database sequence và generator/optimizer để cấp ID. Khi ID đã có, INSERT có thể được tích lũy trong persistence context rồi thực thi lúc flush.

```text
Lấy quyền cấp một nhóm ID từ sequence
    |
persist A -> gán ID A -> xếp INSERT A
persist B -> gán ID B -> xếp INSERT B
persist C -> gán ID C -> xếp INSERT C
    |
flush
    |
Gom những INSERT tương thích
    |
JDBC batch
```

Chỉ dùng SEQUENCE chưa bảo đảm batching đã xảy ra. Vẫn cần batch size dương, transaction phù hợp, statement tương thích và thời điểm flush cho phép tích lũy.

SEQUENCE giải quyết một điều kiện quan trọng của insert batching; nó không tự cấu hình toàn bộ pipeline ghi.

## 5. allocationSize và batch_size tối ưu hai việc khác nhau

| Thuộc tính | Công việc được điều chỉnh |
| --- | --- |
| `@SequenceGenerator(allocationSize = 50)` | Cách generator cấp phát ID từ sequence |
| `hibernate.jdbc.batch_size = 50` | Số statement tương thích tối đa trong một JDBC batch |
| Khoảng flush/clear | Số entity được tích lũy trong persistence context |
| Phạm vi transaction | Những thay đổi cùng commit/rollback |

Một ví dụ giả định:

```text
allocationSize = 50
jdbc.batch_size = 25
flush sau 100 entity
một transaction bao toàn method
```

Các giá trị này có thể phối hợp bình thường. Hai nhóm ID được cấp phát không có nghĩa chỉ có hai JDBC batch; bốn nhóm INSERT không có nghĩa bốn lần commit.

JPA `SequenceGenerator` có `allocationSize` mặc định là 50. Khai báo rõ giá trị giúp người đọc và migration biết ý định cấu hình, tránh suy rằng không ghi thuộc tính này có nghĩa allocation bằng 1. [API SequenceGenerator](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/SequenceGenerator.html).

### allocationSize bằng 1 vẫn có thể batch INSERT

Với generator không cấp phát theo nhóm, Hibernate có thể phải hỏi sequence thường xuyên để lấy từng ID. Nhưng ID vẫn có trước INSERT, nên các INSERT có thể được gom khi các điều kiện khác cho phép.

Khi đó có thể có nhiều lượt lấy ID dù phần INSERT đã được batch. Đây là lý do cần đo cả công việc sinh khóa lẫn công việc ghi hàng.

### allocationSize lớn không tự bật batching

Nếu JDBC batch size bằng 0, hoặc ứng dụng flush sau từng entity, việc cấp ID theo nhóm không tự gom INSERT thành batch lớn.

Ngược lại, tăng batch size không tự giảm số lần lấy ID của một generator allocation bằng 1.

## 6. Hai entity để so sánh cùng workload

Entity dùng IDENTITY:

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "identity_courses")
public class IdentityCourse {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    protected IdentityCourse() {
    }

    public IdentityCourse(String title) {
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
}
```

Entity dùng SEQUENCE:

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
@Table(name = "sequence_courses")
public class SequenceCourse {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sequence_course_generator"
    )
    @SequenceGenerator(
        name = "sequence_course_generator",
        sequenceName = "sequence_course_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, length = 200)
    private String title;

    protected SequenceCourse() {
    }

    public SequenceCourse(String title) {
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
}
```

Đặt mỗi public class ở tệp riêng trong package được ứng dụng scan. Ví dụ giữ cùng các thuộc tính dữ liệu để khác biệt chính nằm ở generator và bảng đích.

Hai constructor tối giản phục vụ phép thử. Validation tiêu đề và invariant nghiệp vụ được bổ sung theo hợp đồng sản phẩm, không liên quan trực tiếp đến cách generator cho phép batching.

## 7. Schema PostgreSQL cho môi trường thực hành mới

```sql
create table identity_courses (
    id bigint generated by default as identity primary key,
    version bigint not null,
    title varchar(200) not null
);

create sequence sequence_course_seq
    start with 1
    increment by 50;

create table sequence_courses (
    id bigint primary key,
    version bigint not null,
    title varchar(200) not null
);
```

Với bảng sequence, Hibernate truyền ID đã được generator cấp vào INSERT. Cột ID không cần có default identity trong ví dụ này.

Với cách cấu hình sequence allocation điển hình trên, initial value và increment của database sequence cần tương thích với mapping. Hibernate hướng dẫn khớp `initialValue`/`allocationSize` với DDL khi schema được quản lý bên ngoài ORM. [An Introduction to Hibernate 6: identifier generation](https://docs.hibernate.org/orm/6.6/introduction/html_single/).

Nếu mapping allocation là 50 nhưng sequence thực tế tăng theo cấu hình khác, có thể gặp lỗi khởi tạo/validation hoặc một cấu hình generator không phù hợp. Đừng tắt kiểm tra schema để làm biến mất một sự không tương thích chưa được hiểu rõ.

Đây là schema mới dành cho thực hành. Không dùng các lệnh tạo lại bảng/sequence này như hướng dẫn chuyển đổi trực tiếp một hệ thống đang có dữ liệu.

## 8. Cấu hình batching cho cả hai biến thể

```yaml
spring:
  jpa:
    properties:
      hibernate.jdbc.batch_size: 50
      hibernate.order_inserts: true
      hibernate.order_updates: true
```

Giữ cấu hình giống nhau khi so sánh.

Trong Hibernate 6.6:

| Biến thể | Kỳ vọng về insert batching |
| --- | --- |
| IdentityCourse | Không có JDBC insert batching cho entity này |
| SequenceCourse | Có thể batch nếu đủ điều kiện |
| SequenceCourse nhưng batch_size bằng 0 | Không bật batching |
| SequenceCourse nhưng flush mỗi phần tử | Không tạo nhóm INSERT lớn |

Order_inserts không biến IDENTITY thành SEQUENCE và không thay thế batch_size. Batch_size là cấu hình của Hibernate; `allocationSize` thuộc generator.

Tên property dưới `spring.jpa.properties` cần giữ đúng định dạng provider mong đợi. Các tùy chọn write batching không phải `hibernate.default_batch_fetch_size` hoặc `@BatchSize` dùng cho việc đọc.

## 9. Service thực hiện hai phép thử độc lập

```java
package com.example.learning;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdBatchExperiment {

    private static final int FLUSH_WINDOW = 200;

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public long insertIdentity(
            Iterable<String> titles) {

        long count = 0;

        for (String title : titles) {
            entityManager.persist(
                new IdentityCourse(title)
            );

            count++;

            if (count % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (count % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return count;
    }

    @Transactional
    public long insertSequence(
            Iterable<String> titles) {

        long count = 0;

        for (String title : titles) {
            entityManager.persist(
                new SequenceCourse(title)
            );

            count++;

            if (count % FLUSH_WINDOW == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }

        if (count % FLUSH_WINDOW != 0) {
            entityManager.flush();
            entityManager.clear();
        }

        return count;
    }
}
```

Gọi từng public method qua bean Spring, trong những lượt thử tách biệt. Không viết một method cùng class gọi nội bộ hai method này rồi giả định annotation của từng lời gọi nội bộ tự tạo các transaction riêng.

Trong cả hai method:

- Cùng dữ liệu đầu vào.
- Cùng khoảng flush/clear.
- Một transaction bao method.
- Không query hoặc saveAndFlush giữa từng entity.
- Không in từng ID ra console trong thời gian đo.

Clear giới hạn số entity đang managed nhưng không giải phóng danh sách đầu vào mà caller vẫn giữ. Iterable cũng không tự bảo đảm nguồn dữ liệu được đọc lazy.

Sau khi clear, những entity đã persist không còn managed trong context đó. Service chỉ trả số lượng, không trả toàn bộ danh sách object detached.

## 10. Dự đoán trước khi đo

Giả sử nhập 1.000 hàng, mỗi entity chỉ tạo một INSERT cùng cấu trúc và không có thao tác khác xen giữa:

| Chiến lược/cấu hình | Công việc lấy ID | Cơ hội gom INSERT |
| --- | --- | --- |
| IDENTITY | Lấy ID qua từng INSERT | Bị giới hạn bởi identity generator trong Hibernate 6.6 |
| SEQUENCE, allocation 1 | Thường cần lấy sequence cho từng ID | Có thể batch INSERT |
| SEQUENCE, allocation 50 | Cấp phát ID theo nhóm | Có thể batch INSERT và giảm lượt lấy sequence |

Với batch_size bằng 50, 1.000 INSERT tương thích có thể hình thành khoảng 20 nhóm đầy trong điều kiện lý tưởng. Đó không phải cam kết toàn transaction chỉ có 20 lần giao tiếp database.

Số lần lấy sequence cụ thể còn phụ thuộc optimizer, trạng thái nhóm ID đã cấp, thời điểm khởi tạo và các tác vụ cùng dùng generator. Không viết test ràng buộc cứng rằng mọi lượt import luôn có chính xác `ceil(N / allocationSize)` câu sequence.

Cách suy nghĩ đúng là tách hai khoản:

```text
Tổng công việc liên quan ID và INSERT
    = công việc cấp ID
    + công việc thực thi INSERT
    + các công việc persistence khác
```

Không so sánh chỉ một trong hai khoản rồi kết luận chiến lược nào tối ưu cho toàn ứng dụng.

## 11. Sequence allocation khác database sequence cache

Một database sequence có thể có thuộc tính CACHE. Đây không phải cùng cấu hình với `allocationSize` trong Hibernate.

| Cơ chế | Vị trí |
| --- | --- |
| Hibernate allocation/optimizer | Generator phía ứng dụng |
| Sequence increment | Định nghĩa đối tượng sequence tại database |
| Sequence cache | Cơ chế cache giá trị sequence tại database |
| JDBC batch | Nhóm tham số/câu lệnh qua JDBC |

Ví dụ, database cache tốt có thể làm thao tác nextval rẻ hơn tại server. Nhưng nếu ứng dụng vẫn gọi database để lấy từng ID, nó không tự xóa các lần giao tiếp đó.

Ngược lại, cấp phát ID theo nhóm ở ứng dụng không có nghĩa có một transaction commit cho cả nhóm ID.

Khi chỉnh cấu hình, hãy ghi rõ bạn đang tối ưu lớp nào thay vì gọi tất cả là “cache 50 ID”.

## 12. PostgreSQL identity có thể dùng sequence bên dưới, vậy tại sao khác?

Trong PostgreSQL, identity column được hỗ trợ bởi cơ chế sequence của database. Tuy vậy, mapping Hibernate IDENTITY và mapping SEQUENCE có hợp đồng tương tác khác nhau.

```text
Mapping IDENTITY:
    Ứng dụng INSERT
    Database sinh ID trong quá trình INSERT
    Hibernate nhận ID

Mapping SEQUENCE:
    Hibernate cấp ID qua sequence/generator
    Ứng dụng đã có ID
    Hibernate có thể xếp INSERT chờ flush
```

Điều quyết định batching ở đây là đường thực thi mà ORM sử dụng, không chỉ cấu trúc vật lý tồn tại trong database.

Vì thế, nhận định “database đều dùng sequence nên hai annotation phải có hiệu năng giống nhau” bỏ qua thời điểm ORM biết ID.

## 13. IDENTITY không ngăn mọi loại batching

Sau khi entity đã tồn tại và có ID, việc UPDATE không cần sinh lại ID.

Nếu tải một nhóm IdentityCourse, sửa trạng thái trong cùng transaction rồi flush, các UPDATE tương thích vẫn có thể được batch theo cấu hình Hibernate.

| Thao tác | IDENTITY ảnh hưởng trực tiếp thế nào? |
| --- | --- |
| INSERT entity mới | Cần nhận ID qua INSERT; hạn chế insert batching |
| UPDATE entity đã có ID | Không cần sinh ID mới; xét điều kiện batching UPDATE |
| DELETE entity đã có ID | Không sinh ID mới; xét cơ chế xóa tương ứng |
| Bulk JPQL UPDATE | Một query tập hợp; không phải quá trình insert generator |

Không nên kết luận “bảng có identity nên tắt batch_size cho toàn ứng dụng”. Workload update hoặc các entity dùng generator khác vẫn có thể hưởng lợi.

Tương tự, một parent dùng identity không có nghĩa mọi INSERT của mọi entity khác trong transaction đều không batch được. Phải xem generator, dependency và action thực tế của từng loại entity.

## 14. saveAll không thay đổi hợp đồng generator

Spring Data JPA `saveAll` không chuyển một entity dùng IDENTITY sang cơ chế cấp ID trước. Nó cũng không tự đổi cấu hình batch_size.

Ngay cả khi các lời gọi save được thực hiện trong cùng transaction:

- IDENTITY vẫn đi theo đường identity generator.
- SEQUENCE vẫn phụ thuộc mapping sequence/optimizer.
- Việc entity được xem là mới hay được merge ảnh hưởng công việc phát sinh.
- Query hoặc flush xen giữa vẫn có thể làm thay đổi cách tích lũy action.

Các vòng persist trong ví dụ biết chắc đối tượng là mới, giúp giảm yếu tố gây nhiễu khi so sánh generator.

Không tự gán một ID giả trước save để “lừa” Hibernate cho phép batching. Việc đó có thể làm sai phân loại trạng thái entity, chọn merge hoặc tạo xung đột khóa.

## 15. Có ID sớm không phải bằng chứng đã lưu bền vững

Với SEQUENCE, có thể thấy ID sau persist trong khi row chưa được INSERT hoặc chưa commit.

Với IDENTITY, có thể đã có INSERT để nhận ID nhưng transaction vẫn có thể rollback.

```text
Có ID
    không suy ra
Đã commit thành công
```

Các hệ quả thực tế:

- Không gửi thông báo “đã tạo thành công” tới hệ thống ngoài chỉ vì object có ID.
- Không dùng ID được cấp làm bằng chứng đăng ký đã tồn tại bền vững.
- Khi kiểm thử rollback, đọc lại dữ liệu sau transaction thay vì chỉ kiểm tra ID trên object.
- Không kỳ vọng rollback thu hồi hoặc xóa mọi dấu vết cấp số.

Thời điểm ID xuất hiện còn có các chi tiết phụ thuộc provider, flush mode và hoàn cảnh persist; không dùng một quan sát ngoài transaction để xây dựng một quy tắc tổng quát khác với hợp đồng generator.

## 16. Khoảng trống ID là hành vi cần chấp nhận

Sequence và allocation theo nhóm có thể tạo khoảng trống:

- Transaction rollback sau khi lấy ID.
- Ứng dụng dừng khi chưa dùng hết nhóm đã cấp.
- Nhiều instance cấp ID đồng thời.
- Cơ chế cache của sequence.

PostgreSQL không thu hồi giá trị nextval chỉ vì transaction sau đó abort; sequence không phải cơ chế cấp số liên tục không có khoảng trống. [PostgreSQL Sequence Manipulation Functions](https://www.postgresql.org/docs/18/functions-sequence.html).

IDENTITY cũng không nên được xem như giải pháp bảo đảm ID liên tục chỉ vì ID được sinh trong INSERT.

Khóa chính kỹ thuật có nhiệm vụ định danh duy nhất. Nếu cần số chứng từ theo quy tắc nghiệp vụ, hãy thiết kế cơ chế riêng với các yêu cầu về thứ tự, tính liên tục và kiểm soát đồng thời tương ứng.

Cũng không coi ID nhỏ hơn là bằng chứng transaction commit trước. Trong nhiều instance, nhóm ID và thứ tự hoàn tất transaction có thể khác nhau.

## 17. Cách xác minh khả năng batching

### Quan sát đúng hai loại thao tác

Cần tách:

1. Câu lấy giá trị sequence hoặc hoạt động cấp ID.
2. INSERT được đưa qua executeBatch.

Log nhiều INSERT không tự chứng minh batching tắt. Hibernate có thể log từng statement/bộ tham số dù việc thực thi JDBC đã được gom nhóm.

### Bật thống kê trong môi trường đo

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true

logging:
  level:
    org.hibernate.engine.internal.StatisticalLoggingSessionEventListener: DEBUG
```

Quan sát session metrics về JDBC batches, statements và thời gian thực thi. Có thể bổ sung công cụ datasource/driver để nhìn addBatch/executeBatch nếu cần.

Đừng nhầm số entity insert với số batch. Cũng không lấy số prepared statements làm một phép đo thay thế hoàn toàn cho số executeBatch.

Nếu chạy nhiều tác vụ đồng thời, thống kê toàn SessionFactory có thể trộn workload. Đo từng biến thể trong môi trường cô lập hoặc sử dụng phạm vi quan sát đủ rõ.

### Không chỉ đo thời gian vòng for

Chi phí có thể dồn tới flush/commit. Thời gian từ đầu lời gọi bean đến sau khi transaction thực sự hoàn tất có ý nghĩa khác với thời gian tạo object.

Nếu test có transaction ngoài, lời gọi service có thể chỉ tham gia và chưa commit khi trả về. Khi so sánh, xác định rõ phạm vi đang đo.

## 18. Một ma trận thực nghiệm hữu ích

Các biến thể cần chạy với dữ liệu và schema test phù hợp:

| Biến thể | Generator | allocationSize | JDBC batch size | Điều cần quan sát |
| --- | --- | --- | --- | --- |
| A | IDENTITY | Không áp dụng | 0 | Baseline insert |
| B | IDENTITY | Không áp dụng | 50 | Giới hạn insert batching không tự biến mất |
| C | SEQUENCE | 1 | 50 | Có thể batch INSERT nhưng lấy ID thường xuyên |
| D | SEQUENCE | 50 | 50 | Phân biệt tối ưu ID và tối ưu INSERT |
| E | SEQUENCE | 50 | 0 | Cấp ID theo nhóm không tự bật JDBC batching |

Biến thể allocation 1 phải có mapping/schema riêng phù hợp. Không để hai generator không tương thích cùng cấp ID cho một bảng đang được ghi rồi coi đó là một phép thử hợp lệ.

Giữ ổn định:

- Số lượng và độ rộng dữ liệu.
- Database, driver, dialect và phiên bản Hibernate.
- Transaction size.
- Khoảng flush/clear.
- Mức logging.
- Số thread và connection.
- Thời gian warm-up.

Đo cả số hàng đúng, thời gian flush/commit, JDBC batch executions, thao tác sequence và bộ nhớ. Không viết một test chỉ assert SEQUENCE phải nhanh hơn IDENTITY theo một tỷ lệ cố định.

## 19. Trước khi đổi chiến lược ID trong hệ thống thật

Đổi annotation không phải toàn bộ migration.

Cần đánh giá:

| Vấn đề | Câu hỏi cần trả lời |
| --- | --- |
| Database | Có hỗ trợ sequence theo cách mapping yêu cầu không? |
| Dữ liệu hiện có | ID mới có tránh trùng toàn bộ hàng đã tồn tại không? |
| Schema | Cột identity/default và sequence sẽ được quản lý thế nào? |
| Nhiều ứng dụng | Có writer khác dùng cùng bảng hoặc generator không? |
| Rolling deployment | Hai phiên bản ứng dụng có thể dùng cấu hình khác nhau không? |
| Allocation/cache | Có nhóm ID đã cấp nhưng chưa dùng ở các instance không? |
| Tích hợp | Có hệ thống ngoài đang tự ghi hoặc suy diễn từ ID không? |
| Kiểm chứng | Có phép thử đúng dữ liệu và khả năng rollback sau chuyển đổi không? |

Không lấy `max(id) + 1` rồi reset sequence trong lúc các writer vẫn hoạt động như một công thức tổng quát. Những nhóm đã cấp, cache và transaction đồng thời cần được xem xét.

Nếu database không có sequence phù hợp, không cố dùng mapping của PostgreSQL nguyên xi. Có thể cần giữ IDENTITY hoặc chọn một thiết kế sinh khóa khác sau khi đánh giá tổng thể.

Mục tiêu là cải thiện chi phí import mà vẫn giữ hợp đồng định danh đúng, không chỉ làm xuất hiện một con số batch đẹp trong log.

## 20. Khi nào nên giữ IDENTITY?

IDENTITY vẫn có thể là lựa chọn hợp lý khi:

- Schema và các writer hiện có được thiết kế quanh identity.
- Workload chủ yếu là tạo từng entity nhỏ.
- Chi phí insert hiện không phải nút thắt đáng kể.
- Database và cách vận hành làm một chiến lược khác phức tạp hơn lợi ích đo được.
- Ứng dụng có workload UPDATE vẫn được hưởng batching độc lập.

Nếu phải ghi khối lượng rất lớn mà không cần lifecycle entity, có thể đánh giá một đường nhập JDBC hoặc cơ chế bulk của database. Đó là một lựa chọn persistence khác, cần kiểm tra mapping, version, auditing và transaction riêng.

Không mặc định SEQUENCE là đáp án bắt buộc chỉ vì nó thuận lợi hơn cho Hibernate insert batching.

## 21. Bài thực hành

1. Tạo hai entity và schema trong môi trường PostgreSQL test mới.
2. Chạy cùng dữ liệu qua hai method của IdBatchExperiment.
3. Bật/tắt batch_size và ghi nhận JDBC batch executions.
4. Trong một biến thể schema riêng, so SEQUENCE allocation 1 và 50.
5. Giữ allocation 50 nhưng flush mỗi entity, giải thích vì sao batch nhỏ.
6. Cập nhật một nhóm IdentityCourse đã lưu, kiểm tra UPDATE batching độc lập với insert generator.
7. Rollback sau khi một entity đã có ID, đọc lại row và quan sát khoảng trống cấp số.
8. Viết kế hoạch chuyển đổi một bảng hiện có, chỉ ra dữ liệu và writer nào cần phối hợp.

Kết quả cần đạt là khả năng giải thích **ID được cấp lúc nào**, **INSERT có thể được tích lũy hay không** và **hai tầng tối ưu sequence allocation/JDBC batching đóng góp gì vào tổng chi phí ghi**.
