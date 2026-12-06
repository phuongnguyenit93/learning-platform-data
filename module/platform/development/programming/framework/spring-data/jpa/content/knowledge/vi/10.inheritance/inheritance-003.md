# Chiến lược SINGLE_TABLE và cột phân biệt

Một hệ thống học tập có thể lưu bài học văn bản và bài học video. Chúng cùng có ID và tiêu đề, nhưng bài văn bản có nội dung chữ, còn video có URL và thời lượng. Nếu hai loại thực sự thuộc cùng một hierarchy nghiệp vụ, JPA có thể ánh xạ chúng bằng kế thừa entity.

Với `SINGLE_TABLE`, cả hierarchy được lưu trong một bảng. Một cột phân biệt, hay discriminator column, cho provider biết mỗi hàng đại diện cho lớp entity cụ thể nào.

Bài học hướng dẫn mapping, thiết kế constraint, truy vấn qua Spring Data JPA và những đánh đổi khi schema hoặc subtype thay đổi. Ví dụ dùng các annotation `jakarta.persistence`; DDL có constraint cụ thể được minh họa bằng PostgreSQL.

## 1. Một hierarchy Java, một bảng dữ liệu

Mô hình Java:

```mermaid
classDiagram
    class Lesson {
        <<abstract>>
        Long id
        String title
    }
    class TextLesson {
        String textBody
    }
    class VideoLesson {
        String videoUrl
        Integer durationSeconds
    }
    Lesson <|-- TextLesson
    Lesson <|-- VideoLesson
```

Bảng vật lý có thể là:

| id | content_type | title | text_body | video_url | duration_seconds |
|---:|---|---|---|---|---:|
| 1 | TEXT | Giao dịch JPA | Nội dung bài viết… | NULL | NULL |
| 2 | VIDEO | Mapping entity | NULL | https://media.example/lesson-2 | 600 |

Mỗi entity cụ thể tương ứng một hàng trong bảng `lesson_content`. Không có một hàng ở bảng cha cộng thêm một hàng ở bảng con như mô hình `JOINED`.

Các cột riêng của subtype phải có khả năng nhận null ở mức vật lý cho những hàng thuộc subtype khác. Đây là đánh đổi được Jakarta Persistence nêu cho single-table inheritance. [Single table per class hierarchy](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

## 2. Ba annotation giữ vai trò khác nhau

| Annotation | Đặt ở đâu trong ví dụ? | Trách nhiệm |
|---|---|---|
| `@Inheritance(strategy=SINGLE_TABLE)` | Root entity `Lesson` | Chọn cách lưu hierarchy |
| `@DiscriminatorColumn` | Root entity `Lesson` | Chọn tên và kiểu cột nhận diện |
| `@DiscriminatorValue` | Từng concrete entity | Chọn giá trị nhận diện loại hàng |

Ví dụ rút gọn:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
        name = "content_type",
        discriminatorType = DiscriminatorType.STRING,
        length = 16)
public abstract class Lesson {
    // ID và thuộc tính chung.
}

@Entity
@DiscriminatorValue("TEXT")
public class TextLesson extends Lesson {
    // Thuộc tính của bài văn bản.
}
```

Root có thể là abstract entity. Abstract ngăn mã Java tạo trực tiếp `new Lesson(...)`, nhưng root vẫn là một entity type có thể dùng trong JPQL, association và repository đa hình.

Discriminator value chỉ cần cho các loại concrete được lưu. Không gán một giá trị để cố tạo hàng của một lớp abstract.

## 3. Khai báo discriminator tường minh

Nếu không khai báo discriminator column khi cơ chế cần nó, mặc định JPA dùng tên `DTYPE`, kiểu `STRING`; chiều dài mặc định của discriminator chuỗi là `31`. Có thể khai báo rõ để schema dễ đọc và quản lý. [API DiscriminatorColumn](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/DiscriminatorColumn.html)

Với discriminator chuỗi, nếu không khai báo value, giá trị mặc định gắn với entity name. Vì vậy đổi tên entity có thể ảnh hưởng tới hợp đồng dữ liệu đã lưu. [API DiscriminatorValue](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/discriminatorvalue)

Trong ví dụ chọn:

```text
TEXT  → TextLesson
VIDEO → VideoLesson
```

Hai giá trị cần duy nhất trong phạm vi hierarchy và đủ ngắn cho `content_type`. Chúng là mã schema ổn định, không phải nhãn giao diện cần dịch sang ngôn ngữ người dùng.

Không dùng tên Java đầy đủ gồm package làm discriminator chỉ vì tiện sinh tự động. Một refactor package không nên vô tình biến thành thay đổi dữ liệu hàng loạt.

Có thể dùng discriminator kiểu `CHAR` hoặc `INTEGER` nếu phù hợp schema. Khi dùng số, vẫn cần bảng quy ước rõ ràng; số `1` không tự giải thích loại nghiệp vụ tốt hơn chuỗi `TEXT`.

## 4. Root entity chứa ID và dữ liệu chung

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.DiscriminatorType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;

@Entity
@Table(name = "lesson_content")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
        name = "content_type",
        discriminatorType = DiscriminatorType.STRING,
        length = 16)
public abstract class Lesson {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected Lesson() {
    }

    protected Lesson(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

ID thuộc root và được dùng chung cho toàn hierarchy. Hai hàng khác subtype không được trùng primary key trong cùng bảng.

Ví dụ dùng identity để giữ phần mapping ngắn. Đó là lựa chọn minh họa, không phải yêu cầu của `SINGLE_TABLE`; có thể chọn generator khác phù hợp với database và nhu cầu nhập theo lô.

Các thuộc tính chung bắt buộc cho mọi loại, như `title`, có thể được bảo vệ bằng `NOT NULL` toàn cột. Constructor kiểm tra rule không blank trong đường tạo đối tượng của ứng dụng; constraint DB tương ứng vẫn là thiết kế riêng.

## 5. Concrete entity chỉ khai báo phần riêng

### 5.1. Bài văn bản

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("TEXT")
public class TextLesson extends Lesson {
    @Column(name = "text_body", length = 10000)
    private String textBody;

    protected TextLesson() {
    }

    public TextLesson(String title, String textBody) {
        super(title);
        if (textBody == null || textBody.isBlank()) {
            throw new IllegalArgumentException("textBody must not be blank");
        }
        this.textBody = textBody;
    }

    public String getTextBody() {
        return textBody;
    }
}
```

### 5.2. Bài video

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("VIDEO")
public class VideoLesson extends Lesson {
    @Column(name = "video_url", length = 1000)
    private String videoUrl;

    @Column(name = "duration_seconds")
    private Integer durationSeconds;

    protected VideoLesson() {
    }

    public VideoLesson(String title, String videoUrl, int durationSeconds) {
        super(title);
        if (videoUrl == null || videoUrl.isBlank()) {
            throw new IllegalArgumentException("videoUrl must not be blank");
        }
        if (durationSeconds <= 0) {
            throw new IllegalArgumentException("durationSeconds must be positive");
        }
        this.videoUrl = videoUrl;
        this.durationSeconds = durationSeconds;
    }

    public String getVideoUrl() {
        return videoUrl;
    }

    public Integer getDurationSeconds() {
        return durationSeconds;
    }
}
```

Mỗi public class nằm trong file Java tương ứng khi triển khai. Không thêm `@Table` riêng vào hai subclass rồi kỳ vọng vẫn có ba bảng trong chiến lược này.

Các cột riêng không được khai báo `nullable=false` trên toàn bảng chỉ vì chúng bắt buộc trong Java subtype. Hàng TEXT không có `duration_seconds`; hàng VIDEO không có `text_body`.

Constructor ở ví dụ mới kiểm tra các rule đã ghi. Validation về độ dài, định dạng URL hoặc nội dung vẫn cần được bổ sung ở ranh giới phù hợp nếu đó là yêu cầu của ứng dụng.

## 6. Constraint theo discriminator thay cho NOT NULL toàn cột

Một migration PostgreSQL minh họa:

```sql
create table lesson_content (
    id bigint generated by default as identity primary key,
    content_type varchar(16) not null,
    title varchar(200) not null,
    text_body varchar(10000),
    video_url varchar(1000),
    duration_seconds integer,
    constraint ck_lesson_content_shape check (
        (
            content_type = 'TEXT'
            and text_body is not null
            and video_url is null
            and duration_seconds is null
        )
        or
        (
            content_type = 'VIDEO'
            and text_body is null
            and video_url is not null
            and duration_seconds is not null
            and duration_seconds > 0
        )
    )
);
```

Constraint mô tả hai hình dạng dữ liệu hợp lệ. Cột riêng vẫn nullable về mặt khai báo để phục vụ loại khác, nhưng một hàng VIDEO không được thiếu thời lượng.

Các điều kiện `is not null` là có chủ đích. SQL có logic ba giá trị; một biểu thức so sánh với null có thể cho kết quả unknown. Không chỉ viết `duration_seconds > 0` rồi mặc định nó đồng thời thay thế điều kiện không null trong mọi check.

Check trong ví dụ không loại chuỗi chỉ có khoảng trắng. Nếu cần bảo vệ rule đó ở DB, thêm biểu thức phù hợp với database và hợp đồng chuỗi của hệ thống.

Không giả định JPA tự sinh nguyên constraint có điều kiện này từ constructor hoặc annotation của subclass. Quản lý nó trong migration và kiểm tra trên database đích.

## 7. Provider ghi và đọc cột phân biệt

Khi persist:

```java
entityManager.persist(new TextLesson("Giao dịch", "Nội dung bài học"));
entityManager.persist(new VideoLesson(
        "Mapping entity", "https://media.example/mapping", 600));
```

SQL có thể mang ý nghĩa như:

```sql
insert into lesson_content (title, text_body, content_type)
values (?, ?, 'TEXT');

insert into lesson_content (title, video_url, duration_seconds, content_type)
values (?, ?, ?, 'VIDEO');
```

Đây là SQL khái niệm. Thứ tự cột, tham số, cách trả ID và các cột null có thể khác theo provider/dialect.

Mã nghiệp vụ không cần gán một field `contentType` để provider biết loại. Lớp entity cụ thể và mapping discriminator đã cung cấp thông tin đó.

Khi đọc một hàng qua root, provider dùng discriminator để xác định subtype cần materialize. Discriminator không chỉ phục vụ một bộ lọc WHERE; nó là một phần của ánh xạ giữa dữ liệu và kiểu đối tượng.

Nếu database chứa discriminator không được mapping, đừng kỳ vọng provider tự bỏ qua hoặc tạo một root abstract. Đó là dữ liệu/schema không tương thích cần được phát hiện và xử lý có chủ đích.

## 8. Repository trên root là repository đa hình

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface LessonRepository extends JpaRepository<Lesson, Long> {
    List<Lesson> findByTitleContainingIgnoreCase(String title);
}
```

Repository có thể lưu các subtype:

```java
Lesson text = repository.save(
        new TextLesson("Giao dịch", "Nội dung về transaction"));

Lesson video = repository.save(
        new VideoLesson("Khóa lạc quan", "https://media.example/locking", 480));
```

`findAll`, `findById` hoặc truy vấn theo title trên root có thể trả `TextLesson` và `VideoLesson`. Root abstract không làm truy vấn đa hình mất hợp lệ.

Không assume mọi phần tử trả về là video rồi ép kiểu toàn bộ danh sách. Nếu luồng nghiệp vụ chỉ phục vụ video, chọn query hoặc repository theo subtype để ý định rõ hơn.

Một repository subtype:

```java
public interface VideoLessonRepository
        extends JpaRepository<VideoLesson, Long> {
    List<VideoLesson> findByDurationSecondsGreaterThanEqual(Integer seconds);
}
```

Cần import `JpaRepository` và `List` như ví dụ trước. Truy vấn trên subtype chỉ xét subtype đó và các subtype con của nó nếu hierarchy sau này được mở rộng.

## 9. JPQL dùng kiểu entity, không nhất thiết dùng raw discriminator

Truy vấn toàn hierarchy:

```jpql
select l
from Lesson l
order by l.id
```

Truy vấn video:

```jpql
select v
from VideoLesson v
where v.durationSeconds >= :minimumSeconds
order by v.id
```

Truy vấn exact type qua root:

```jpql
select l
from Lesson l
where type(l) = VideoLesson
```

`TYPE` diễn tả loại cụ thể. Nếu sau này `VideoLesson` có subclass khác, exact-type filter và truy vấn từ `VideoLesson` không nhất thiết có cùng tập kết quả: truy vấn entity có tính đa hình, còn exact type chỉ chọn đúng type.

`content_type` là tên cột SQL, không tự trở thành thuộc tính JPQL tên `contentType`. Trong ví dụ không có persistent property đó, nên một derived query `findByContentType(...)` trên root không có cơ sở chỉ vì database có discriminator column.

Nếu cần truy cập thuộc tính subtype từ một biểu thức root, có thể đánh giá `TREAT` theo nhu cầu truy vấn. Thường một query trực tiếp trên subtype sẽ dễ đọc hơn việc thêm downcast không cần thiết.

## 10. Không map discriminator như một field có thể sửa tùy ý

Mẫu dễ gây nhầm:

```java
@Column(name = "content_type")
private String contentType;
```

Provider đã quản lý cột đó cho inheritance. Thêm một mapping writable khác có thể gây trùng mapping hoặc khiến người đọc tưởng có thể đổi subclass bằng một setter.

Nếu thật sự cần xem mã discriminator trong đối tượng, phải đánh giá mapping read-only và hành vi provider, hoặc biểu diễn loại qua DTO/hành vi Java. Không cần thêm field đó cho ví dụ cơ bản.

Cũng phân biệt:

- Loại entity: TEXT hay VIDEO, ảnh hưởng cấu trúc và mapping.
- Trạng thái vòng đời: DRAFT, PUBLISHED, ARCHIVED.

Trạng thái thường thay đổi theo nghiệp vụ và có thể là một thuộc tính enum bình thường. Không dùng discriminator như cột trạng thái chỉ vì cả hai đều có một tập giá trị nhỏ.

## 11. Đổi discriminator không phải đổi một chuỗi bình thường

Một đối tượng Java đang là `TextLesson` không biến thành `VideoLesson` sau khi chạy SQL sửa `content_type`.

Nếu sửa trực tiếp DB trong khi persistence context đang giữ đối tượng cũ, provider vẫn có thể nhìn thấy kiểu và state đã load trước đó. Cache cấp hai, association và các instance khác còn làm vấn đề phức tạp hơn.

Nếu nghiệp vụ thường xuyên yêu cầu đổi loại:

1. Xác định có thật sự là quan hệ kế thừa ổn định hay chỉ là một nội dung có nhiều thành phần/cấu hình.
2. Đánh giá composition hoặc mô hình khác phù hợp hơn.
3. Nếu phải chuyển dữ liệu, thiết kế transaction/migration bảo toàn ID, reference và constraint theo yêu cầu.
4. Xử lý persistence context và cache có liên quan; không coi đây là một setter thông thường.

Không cung cấp một câu `UPDATE content_type` đơn lẻ như giải pháp chung cho chuyển subtype. Hàng mới phải có hình dạng đúng và các reader phải hiểu kiểu mới.

## 12. Hiệu năng: một bảng không đồng nghĩa không có đánh đổi

Một query đa hình không cần join các bảng của hierarchy chỉ để lấy các thuộc tính kế thừa. Đây là lợi thế thường thấy của `SINGLE_TABLE`. Tuy nhiên, association từ bài học tới tác giả, khóa học hoặc tài nguyên khác vẫn có thể phát sinh join/N+1 theo mapping và fetch plan.

Những chi phí cần cân nhắc:

- Bảng chứa tổng tập cột của mọi subtype, có thể rộng và nhiều null.
- Query trả entity có thể đọc nhiều cột hơn một projection phục vụ màn hình nhỏ.
- Mọi subtype cùng chịu tải ghi, index và vận hành của một bảng.
- Thêm subtype có thể kéo theo thêm cột và migration cho bảng dùng chung.
- Bảng quá rộng và các thuộc tính lớn có thể làm pattern I/O khác dự kiến.

Không khẳng định SINGLE_TABLE luôn nhanh nhất với mọi workload. Đo theo truy vấn, độ rộng hàng, index, tỷ lệ subtype và đặc điểm database thực.

Nếu query thường lọc loại rồi sắp theo ID, có thể đánh giá index như:

```sql
create index ix_lesson_content_type_id
    on lesson_content (content_type, id);
```

Đây là ứng viên theo pattern cụ thể, không phải index bắt buộc. Một cột discriminator chỉ có hai giá trị thường có độ phân biệt thấp; index riêng trên nó chưa chắc hữu ích. Kiểm tra execution plan trước và sau với dữ liệu đại diện.

Với unique rule chỉ áp dụng cho một subtype, cân nhắc constraint/index có điều kiện theo khả năng database. Một `UNIQUE` toàn cột trên bảng chung có thể có phạm vi khác với điều nghiệp vụ thật sự muốn.

## 13. So sánh ngắn với các mô hình khác

| Mô hình | Cách lưu | Khi cần xem xét |
|---|---|---|
| `SINGLE_TABLE` | Một bảng cho hierarchy, có discriminator | Nhiều query đa hình, subtype không làm schema quá rộng |
| `JOINED` | Bảng root và các bảng subtype liên kết theo PK | Muốn tách cột riêng và ràng buộc từng bảng, chấp nhận join |
| `TABLE_PER_CLASS` | Bảng cho từng concrete type | Một số mô hình/query đặc thù; cần đánh giá union và khả năng provider |
| `@MappedSuperclass` | Kế thừa mapping vào các entity khác | Chỉ muốn tái sử dụng field, không cần entity root đa hình |
| Composition | Entity liên kết tới thành phần khác | Loại/cấu trúc thay đổi hoặc không có quan hệ “là một” ổn định |

`@MappedSuperclass` không tự tạo một entity root có thể dùng trong JPQL như `Lesson`. Nó không tương đương SINGLE_TABLE chỉ vì mã Java cũng dùng `extends`.

Chọn kế thừa vì có chung một vài field dễ dẫn tới một hierarchy khó phát triển. Trước hết cần xem các subtype có thể được dùng thay thế ở những nghiệp vụ chung hay không.

## 14. Kiểm thử ghi và đọc đúng subtype

Một test round-trip minh họa:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class LessonInheritanceTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void restoresConcreteTypesWhenLoadingThroughRoot() {
        TextLesson text = new TextLesson("Transaction", "Nội dung bài học");
        VideoLesson video = new VideoLesson(
                "Mapping", "https://media.example/mapping", 600);

        entityManager.persist(text);
        entityManager.persist(video);
        entityManager.flush();

        Long textId = text.getId();
        Long videoId = video.getId();
        entityManager.clear();

        Lesson loadedText = entityManager.find(Lesson.class, textId);
        Lesson loadedVideo = entityManager.find(Lesson.class, videoId);

        assertThat(loadedText).isInstanceOf(TextLesson.class);
        assertThat(((TextLesson) loadedText).getTextBody())
                .isEqualTo("Nội dung bài học");

        assertThat(loadedVideo).isInstanceOf(VideoLesson.class);
        assertThat(((VideoLesson) loadedVideo).getDurationSeconds())
                .isEqualTo(600);
    }
}
```

`clear()` quan trọng vì nếu không, `find` có thể trả chính đối tượng đang managed, chưa chứng minh provider đã đọc discriminator từ DB để dựng lại loại.

Test này chỉ kiểm tra mapping round-trip trong database của test. Để kiểm tra các CHECK/DDL PostgreSQL, chạy migration trên PostgreSQL test, dùng datasource phù hợp và tránh việc test tự thay database bằng một hệ khác ngoài ý định.

Không so sánh chính xác `getClass()` trong mọi tình huống có proxy chỉ để kiểm tra entity thuộc subtype. Assertion `isInstanceOf` thường diễn tả điều cần chứng minh rõ hơn.

## 15. Ma trận kiểm chứng schema và truy vấn

| Tình huống | Điều cần xác nhận |
|---|---|
| Persist TEXT hợp lệ | Một hàng, discriminator TEXT, cột video null |
| Persist VIDEO hợp lệ | Một hàng, discriminator VIDEO, cột text null |
| Load qua root | Khôi phục đúng concrete type |
| Query root | Có thể trả nhiều subtype |
| Query VideoLesson | Không trả TextLesson |
| SQL trực tiếp tạo VIDEO thiếu duration | Constraint DB từ chối theo chính sách |
| SQL trực tiếp dùng loại lạ | Constraint/migration bảo vệ tập loại hợp lệ |
| Đổi entity name nhưng giữ DiscriminatorValue | Dữ liệu cũ vẫn nhận diện theo mã ổn định |
| Query phân trang đa hình | Thứ tự ổn định và phạm vi kết quả đúng |
| Thêm subtype mới | Reader, writer và constraint đã phối hợp đúng |

Để kiểm tra constraint DB, dùng SQL/JDBC trong môi trường test hoặc một đường ghi thực sự đi tới DB. Constructor Java đã từ chối dữ liệu sai không chứng minh check constraint đã có trong schema.

Khi phân trang, đặt thứ tự có yếu tố duy nhất như ID để giảm kết quả không ổn định do title trùng. Cũng kiểm tra projection phù hợp nếu màn hình chỉ cần vài field chung thay vì toàn entity.

## 16. Thêm subtype và đổi mã discriminator an toàn

Giả sử thêm `QuizLesson` với mã `QUIZ`:

1. Thêm các cột riêng cần thiết theo kế hoạch tương thích.
2. Cập nhật constraint hình dạng để chấp nhận loại mới khi phù hợp.
3. Triển khai reader hiểu subtype mới.
4. Chỉ bật writer tạo QUIZ khi các reader liên quan đã có khả năng đọc.
5. Kiểm tra root query, repository đa hình, serialization và API đang dựa trên các type cũ.

Trong rolling deployment, instance cũ có thể chưa biết discriminator mới nhưng vẫn chạy query root trên bảng chung. Việc “schema đã thêm cột thành công” chưa giải quyết tương thích của ORM reader.

Nếu đổi mã `TEXT` thành mã khác, cần migration dữ liệu và kế hoạch tương thích. Chỉ đổi annotation làm dữ liệu hiện hữu không tự được viết lại.

Không tùy tiện thêm một fallback Hibernate riêng cho discriminator lạ rồi coi như mọi dữ liệu đã hợp lệ. Fallback có thể là một giải pháp schema legacy có chủ đích, nhưng cần hiểu kiểu dữ liệu, query và rule nghiệp vụ mà nó đại diện.

## 17. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi subclass vẫn có bảng riêng | Thiết kế schema không khớp SINGLE_TABLE | Một bảng chứa cả thuộc tính chung và riêng |
| Cột riêng bắt buộc nên đặt NOT NULL toàn cột | Hàng của subtype khác không thể lưu | Dùng nullable vật lý và constraint theo loại |
| Discriminator chỉ là enum trạng thái | Đổi dữ liệu nhưng object/caches vẫn sai kiểu | Phân biệt subtype với lifecycle status |
| Không khai báo mã tường minh | Refactor tên entity có thể ảnh hưởng dữ liệu | Chọn DiscriminatorValue ổn định |
| Cột SQL tự có thành thuộc tính JPQL | Query/derived method không hợp lệ | Dùng type, query subtype hoặc mapping có chủ đích |
| Query root chỉ trả root | Bỏ qua tính đa hình | Xử lý danh sách nhiều concrete type |
| Một bảng nên không có N+1 | Bỏ qua association và fetch plan | Kiểm tra SQL cho quan hệ ngoài hierarchy |
| Không clear khi test subtype | Chỉ kiểm tra đối tượng cũ trong context | Flush, clear rồi đọc lại |
| Thêm subtype chỉ là thêm class | Constraint và reader cũ không tương thích | Phối hợp migration và rollout |
| Luôn chọn inheritance để tái sử dụng field | Hierarchy nghiệp vụ yếu, khó đổi loại | Đánh giá MappedSuperclass hoặc composition |

## 18. Bài thực hành

Xây hierarchy bài học theo ví dụ:

1. Tạo root abstract cùng discriminator chuỗi tường minh.
2. Tạo hai concrete subtype, không khai báo bảng riêng.
3. Viết migration một bảng với constraint hình dạng theo loại.
4. Lưu mỗi loại, clear context rồi load qua root để kiểm tra type.
5. Viết một root query và một subtype query; đối chiếu SQL và kết quả.
6. Thử tạo dữ liệu sai bằng SQL trong lab, xác nhận constraint từ chối.
7. Thiết kế thêm một subtype thứ ba và liệt kê thay đổi schema/reader/writer.
8. Giải thích vì sao đổi trạng thái xuất bản không nên thay discriminator.

Ghi rõ những điều được bảo vệ bởi constructor, validation, JPA mapping và database. Một lớp bảo vệ hoạt động không tự chứng minh các lớp còn lại đã đúng.

## 19. Tiêu chí hoàn thành

Sau bài học, cần làm được:

- Giải thích một bảng cho toàn hierarchy và vai trò discriminator khi materialize entity.
- Đặt đúng các annotation ở root và concrete subtype.
- Chọn discriminator value ổn định, không phụ thuộc nhãn giao diện hoặc refactor tùy ý.
- Thiết kế cột riêng nullable vật lý và constraint theo subtype khi cần.
- Dùng repository/JPQL đa hình đúng phạm vi, không nhầm tên cột với property.
- Đánh giá lợi ích query một bảng cùng chi phí schema rộng và workload chung.
- Kiểm chứng round-trip và constraint bằng đúng lớp test.
- Phối hợp thay đổi subtype/discriminator với schema và phiên bản reader.

SINGLE_TABLE phù hợp khi hierarchy có ý nghĩa nghiệp vụ và lợi ích đọc đa hình đáng kể. Cột phân biệt là hợp đồng giữa dữ liệu đã lưu và kiểu entity; quản lý nó cùng constraint, truy vấn và kế hoạch phát triển schema giúp giữ mô hình nhất quán khi hệ thống thay đổi.