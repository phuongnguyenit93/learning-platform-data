# Phân biệt quan hệ đơn hướng, hai hướng và phía sở hữu

Khi ánh xạ quan hệ entity, cần trả lời hai câu hỏi độc lập: **mã Java có thể đi theo những hướng nào** và **thuộc tính nào quyết định liên kết được ghi xuống database**. Câu hỏi đầu nói về đơn hướng/hai hướng; câu hỏi sau nói về owning side, tức phía sở hữu của mapping.

Trong chương **Quan hệ đơn** của Spring Data JPA, bài học này tập trung vào ManyToOne và OneToOne. Ví dụ dùng Jakarta Persistence và mapping khóa ngoại trực tiếp. Những mô hình join table hoặc khóa chính dùng chung có chi tiết riêng, nhưng không thay nguyên tắc phải xác định rõ hướng điều hướng và nguồn ghi liên kết.

## 1. Ba khái niệm không nên gộp làm một

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Cardinality | Mỗi đối tượng liên kết tối đa bao nhiêu đối tượng phía kia? | Nhiều Course cùng một Instructor |
| Direction | Có reference để đi theo hướng nào trong object model? | Course biết Instructor, Instructor không giữ Course |
| Ownership | Mapping nào điều khiển giá trị liên kết được ghi? | Course.instructor ghi courses.instructor_id |

Một quan hệ ManyToOne có thể đơn hướng hoặc là một nửa của quan hệ hai hướng. Một quan hệ OneToOne cũng có thể đơn hướng hoặc hai hướng.

“Owner” ở đây không đồng nghĩa với:

- Đối tượng quan trọng hơn trong nghiệp vụ.
- Aggregate root.
- Entity được repository.save đầu tiên.
- Entity có cascade.
- Bảng được tạo trước.

Ownership là quy tắc của mapping persistence. Các quyết định nghiệp vụ khác vẫn cần thiết kế riêng.

## 2. Quan hệ đơn hướng là gì?

Ví dụ:

```text
Course ──instructor──> Instructor
```

Course có thuộc tính instructor. Instructor không có thuộc tính courses.

Mã Java đi trực tiếp được:

```java
course.getInstructor();
```

Không có lời gọi instructor.getCourses() nếu lớp Instructor không khai báo phương thức đó.

Điều này không có nghĩa database chỉ join được một chiều. SQL vẫn có thể truy vấn các Course theo instructor_id; repository cũng có thể có query lấy danh sách khóa học của một giảng viên mà không cần thêm collection vào Instructor.

Chọn đơn hướng khi nhu cầu điều hướng ngược không đủ quan trọng để duy trì thêm reference. Không cần biến mọi foreign key thành một quan hệ hai hướng chỉ để mô hình trông đối xứng.

## 3. Ví dụ ManyToOne đơn hướng

Giả sử một giảng viên dạy nhiều khóa học, mỗi khóa học có một giảng viên.

Phần mapping trong Course:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "instructor_id", nullable = false)
private Instructor instructor;
```

Instructor là entity có khóa chính riêng và không cần có collection Course.

Mô hình bảng:

```text
instructors
  id                 PRIMARY KEY
  name

courses
  id                 PRIMARY KEY
  title
  instructor_id      FOREIGN KEY -> instructors.id
```

Trong mapping khóa ngoại này:

- Course.instructor là phía sở hữu.
- instructor_id nằm trong bảng courses.
- Nhiều dòng courses có thể có cùng instructor_id.
- Không thêm unique cho instructor_id nếu nghiệp vụ thực sự là nhiều khóa học cho cùng giảng viên.

ManyToOne biểu diễn một reference đơn trị ở phía Course; trường hợp hai hướng dùng phía OneToMany làm inverse qua mappedBy. Xem [Jakarta Persistence: ManyToOne](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne.html).

Các snippet cần import jakarta.persistence và nằm trong entity đầy đủ của dự án.

## 4. Thêm hướng ngược không tạo thêm một liên kết vật lý

Nếu nghiệp vụ thật sự cần Instructor điều hướng tới các Course, có thể thêm:

```java
@OneToMany(mappedBy = "instructor")
private List<Course> courses = new ArrayList<>();
```

Mô hình object trở thành:

```text
Course.instructor ──> Instructor
Course            <── Instructor.courses
```

Đây là hai reference Java biểu diễn **cùng một quan hệ**. Trong mapping này vẫn chỉ cần khóa ngoại courses.instructor_id.

mappedBy="instructor" nói rằng collection Instructor.courses được ánh xạ bởi thuộc tính Course.instructor ở phía kia. Nó không yêu cầu tạo cột instructors.courses hoặc một foreign key mới để “đi ngược”.

Bài này không đi sâu quản lý collection; ví dụ dùng nó để làm rõ cặp ManyToOne/OneToMany. Xem [OneToMany mappedBy](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html).

## 5. Phía sở hữu điều khiển việc ghi liên kết

Với một quan hệ hai hướng, có hai nguồn trạng thái trong bộ nhớ. JPA cần biết nguồn nào quyết định mapping liên kết lúc đồng bộ database.

Trong những mapping FK của bài:

| Quan hệ | Owning side | Inverse side |
|---|---|---|
| Course — Instructor | Course.instructor có JoinColumn | Instructor.courses có mappedBy |
| Learner — LearnerProfile | LearnerProfile.learner có JoinColumn | Learner.profile có mappedBy |

Phía inverse không phải “vô dụng” hoặc “chỉ để đọc SQL”. Nó cung cấp khả năng điều hướng, có thể có cấu hình fetch/cascade và tham gia logic object model. Nhưng không dùng thay đổi reference inverse như nguồn thay thế cho thuộc tính sở hữu khi ghi cùng liên kết.

Owning side được xác định cho **từng association**. Một entity có thể sở hữu quan hệ này và là inverse trong quan hệ khác.

## 6. OneToOne: xác định FK và ràng buộc duy nhất

Giả sử:

- Một Learner có tối đa một LearnerProfile.
- Mỗi LearnerProfile phải thuộc một Learner.
- FK learner_id nằm ở learner_profiles.
- learner_id phải unique để một Learner không có hai profile.

Mô hình:

```mermaid
erDiagram
    LEARNERS ||--o| LEARNER_PROFILES : "có hồ sơ"
    LEARNERS {
        bigint id PK
        varchar full_name
    }
    LEARNER_PROFILES {
        bigint id PK
        varchar biography
        bigint learner_id FK,UK
    }
```

Đây là một quan hệ hai hướng trong Java, nhưng database vẫn dùng một FK.

Nếu learner_id không unique, schema cho phép nhiều profile trỏ cùng Learner. Chỉ ý định OneToOne trong mã không thay việc kiểm tra constraint thật của schema được triển khai.

JoinColumn mô tả cột join; với OneToOne hoặc ManyToOne dùng FK trực tiếp, cột nằm ở bảng của source entity mang mapping. Xem [JoinColumn API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/JoinColumn.html).

## 7. Entity Learner là phía inverse

Tệp Learner.java:

```java
package com.example.learner;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "learners")
public class Learner {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @OneToOne(mappedBy = "learner", fetch = FetchType.LAZY)
    private LearnerProfile profile;

    protected Learner() {
    }

    public Learner(String fullName) {
        this.fullName = Objects.requireNonNull(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public LearnerProfile getProfile() {
        return profile;
    }

    public void attachProfile(LearnerProfile profile) {
        Objects.requireNonNull(profile);
        if (this.profile != null && this.profile != profile) {
            throw new IllegalStateException(
                    "Learner already has a profile");
        }
        profile.assignLearner(this);
        this.profile = profile;
    }
}
```

mappedBy="learner" trỏ tới thuộc tính learner trong LearnerProfile, không phải tên cột learner_id.

Helper attachProfile dành cho việc gắn profile ban đầu và giữ cả hai phía nhất quán. Nó không phải một implementation đầy đủ cho nghiệp vụ thay thế, chuyển chủ hoặc xóa profile. Những thao tác đó cần quy tắc và thứ tự cập nhật riêng.

Ví dụ dùng field access vì Id và mapping nằm trên field. Nếu dự án dùng property access, đặt annotation nhất quán trên getter theo access strategy.

## 8. LearnerProfile là phía sở hữu

Tệp LearnerProfile.java:

```java
package com.example.learner;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "learner_profiles")
public class LearnerProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(length = 1000)
    private String biography;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
            name = "learner_id",
            nullable = false,
            unique = true)
    private Learner learner;

    protected LearnerProfile() {
    }

    public LearnerProfile(String biography) {
        this.biography = biography;
    }

    public Long getId() {
        return id;
    }

    public String getBiography() {
        return biography;
    }

    public Learner getLearner() {
        return learner;
    }

    void assignLearner(Learner learner) {
        Objects.requireNonNull(learner);
        if (this.learner != null && this.learner != learner) {
            throw new IllegalStateException(
                    "Profile already belongs to another learner");
        }
        this.learner = learner;
    }
}
```

Cặp OneToOne dùng mappedBy ở phía không sở hữu để chỉ thuộc tính sở hữu. Cascade mặc định không có; LAZY là yêu cầu gợi ý theo hợp đồng JPA chứ không bảo đảm mọi tình huống luôn không có truy vấn phụ. Xem [OneToOne API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToOne.html).

Learner có thể là trung tâm của nghiệp vụ nhưng LearnerProfile vẫn sở hữu FK của mapping. Không cần chuyển FK sang bảng learners chỉ để tên “owner” trùng với aggregate root.

## 9. Vì sao phải đồng bộ cả hai phía?

Xét ba trường hợp trong bộ nhớ:

| Trạng thái được thay đổi | Database có thể dựa vào đâu? | Object graph |
|---|---|---|
| Chỉ Learner.profile | Owner LearnerProfile.learner chưa đúng | Có thể không lưu được liên kết mong đợi |
| Chỉ LearnerProfile.learner | FK có nguồn đúng nếu entity được quản lý/lưu phù hợp | Learner.profile có thể vẫn null hoặc cũ |
| Cả hai | Owner đúng | Điều hướng hai phía nhất quán |

JPA không tự gọi các setter để giữ hai field Java đồng bộ ngay sau mỗi phép gán của ứng dụng.

Ví dụ khái niệm:

```text
learner.profile = profile
profile.learner = null
```

Đây là một graph mâu thuẫn. Nó chưa đáp ứng hợp đồng mandatory của phía profile. Một lời gọi save ở Learner không tự suy luận mọi ý định nghiệp vụ từ reference inverse rồi sửa FK.

Cũng cần tránh kết luận ngược quá mạnh: nếu có cascade và graph sở hữu đã đúng, gọi save trên phía inverse vẫn có thể dẫn tới persist/merge các đối tượng liên quan. **Ownership và nơi bắt đầu lời gọi save không phải cùng một khái niệm.**

Dùng helper để bảo vệ invariant thay vì phát tán nhiều cặp setter ở controller/service.

## 10. Lưu hai entity trong một transaction

Ví dụ dùng EntityManager trong một phương thức service đã có transaction:

```java
Learner learner = new Learner("Nguyễn An");
LearnerProfile profile =
        new LearnerProfile("Đang học persistence");

learner.attachProfile(profile);

entityManager.persist(learner);
entityManager.persist(profile);
```

Không cấu hình cascade trong hai entity nên ví dụ lưu tường minh cả hai. Target Learner được persist trước profile tham chiếu nó; JPA/provider vẫn quản lý SQL và thời điểm flush theo chiến lược ID.

Với Spring Data JPA, có thể dùng các repository tương ứng trong cùng ranh giới @Transactional. save dùng persist hoặc merge theo việc entity được xác định là mới hay đã tồn tại; nó không thay đổi phía sở hữu của association. Xem [Spring Data JPA: Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

Một operation nghiệp vụ tạo cả hai thường cần transaction service bao phủ các lời gọi, thay vì coi hai save độc lập là một đơn vị nguyên tử. Xem [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

Không dùng saveAndFlush sau mọi phép gán chỉ để buộc liên kết xuất hiện. Trước hết kiểm tra owner và trạng thái entity có đúng không.

## 11. Ownership khác cascade, fetch và orphan removal

| Cơ chế | Quyết định |
|---|---|
| Ownership | Thuộc tính nào ghi liên kết |
| Cascade | Operation nào lan sang đối tượng liên quan |
| Fetch | Dữ liệu liên quan được nạp theo yêu cầu nào |
| Orphan removal | Có xóa entity khi bị loại khỏi quan hệ theo mô hình hỗ trợ không |
| Constraint database | Giá trị nào được database chấp nhận |

Ví dụ:

- Cascade PERSIST không sửa một owner đang trỏ sai.
- LAZY không chuyển ownership.
- EAGER không đảm bảo mọi dữ liệu luôn được lấy bằng một JOIN duy nhất.
- Gán inverse về null không tự đồng nghĩa DELETE khi chưa có chính sách xóa phù hợp.
- Cascade REMOVE trên ManyToOne tới một Instructor dùng chung có thể sai nghiêm trọng về nghiệp vụ.

Hai entity ví dụ cố ý không bật CascadeType.ALL hoặc orphanRemoval. Chỉ thêm chúng khi vòng đời đối tượng yêu cầu và có kiểm thử cho hành vi xóa/thay thế.

Quan hệ hai hướng không mặc định hiệu quả hơn một hướng. Nó thêm khả năng điều hướng và thêm trách nhiệm quản lý graph. Các cách mapping và fetch có thể tham khảo [Hibernate ORM: Associations](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#associations).

## 12. Những hiểu nhầm về mappedBy

### mappedBy không phải tên cột

Đúng:

```java
@OneToOne(mappedBy = "learner")
private LearnerProfile profile;
```

Sai với entity đã trình bày:

```java
@OneToOne(mappedBy = "learner_id")
private LearnerProfile profile;
```

learner_id là cột, còn learner là attribute Java phía sở hữu.

### Không đặt mappedBy ở cả hai phía

Nếu cả hai đều nói quan hệ do phía kia map, không có nguồn sở hữu hợp lệ cho cùng association theo thiết kế.

### Không đặt JoinColumn mới ở cả hai phía để “làm hai hướng”

Ví dụ learners.profile_id và learner_profiles.learner_id tạo hai FK có thể độc lập, không tự biến thành hai phía của một association duy nhất. Chúng có thể mâu thuẫn: Learner A trỏ Profile B nhưng Profile B lại trỏ Learner C.

Nếu thực sự cần hai quan hệ độc lập, đặt tên và invariant riêng. Nếu chỉ cần điều hướng hai phía của cùng một quan hệ, dùng owner và mappedBy nhất quán.

### Không dùng insertable=false, updatable=false như từ đồng nghĩa

Đó là cờ điều khiển ghi cột, không phải cách thay thế khái niệm inverse. Một thiết kế map cùng cột qua nhiều thuộc tính cần được giải thích riêng để tránh duplicate mapping hoặc hai nguồn ghi.

## 13. Kiểm thử dữ liệu sau flush và clear

Chỉ assert learner.getProfile() trả profile ngay sau helper mới chứng minh object graph, chưa chứng minh FK được lưu.

Một integration test minh họa:

```java
package com.example.learner;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class LearnerRelationshipTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void persistsOneRelationshipAndLoadsBothDirections() {
        Learner learner = new Learner("Nguyễn An");
        LearnerProfile profile =
                new LearnerProfile("Đang học persistence");
        learner.attachProfile(profile);

        entityManager.persist(learner);
        entityManager.persist(profile);
        entityManager.flush();

        Long learnerId = learner.getId();
        Long profileId = profile.getId();
        entityManager.clear();

        Learner loadedLearner =
                entityManager.find(Learner.class, learnerId);
        LearnerProfile loadedProfile =
                entityManager.find(LearnerProfile.class, profileId);

        assertNotNull(loadedLearner.getProfile());
        assertNotNull(loadedProfile.getLearner());
        assertEquals(
                profileId,
                loadedLearner.getProfile().getId());
        assertEquals(
                learnerId,
                loadedProfile.getLearner().getId());

        Number storedForeignKey = (Number) entityManager
                .getEntityManager()
                .createNativeQuery(
                        "select learner_id from learner_profiles where id = :id")
                .setParameter("id", profileId)
                .getSingleResult();

        assertEquals(learnerId.longValue(), storedForeignKey.longValue());
    }
}
```

Giả định dự án có main configuration, scan hai entity, starter data-jpa, starter-test và database test phù hợp. IDENTITY phải được database của ví dụ hỗ trợ.

@DataJpaTest chạy test tập trung vào JPA theo cấu hình transaction/database test. Xem [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

Test kiểm tra FK và khả năng điều hướng sau load mới. Nó không bảo đảm số câu SQL hoặc hành vi lazy giống nhau trên mọi provider. Kiểm thử constraint và dialect quan trọng cần chạy thêm trên database mục tiêu.

## 14. Ràng buộc 1–1 và optional không hoàn toàn đối xứng

Trong ví dụ:

- learner_profiles.learner_id NOT NULL buộc mỗi profile có learner.
- UNIQUE buộc tối đa một profile cho mỗi learner.
- Learner.profile có thể null vì learner có thể chưa tạo profile.

FK ở bảng profile không tự buộc mọi dòng learner phải có một dòng profile. Nếu nghiệp vụ yêu cầu “mọi learner luôn có profile”, cần bảo vệ bằng quy trình tạo, constraint/mô hình phù hợp và transaction; chỉ nhìn NOT NULL ở bảng profile chưa đủ.

Tương tự, helper kiểm tra trên object graph không thay constraint UNIQUE khi hai transaction đồng thời cùng tạo profile cho một learner.

Khi thay thế profile, thứ tự DELETE/INSERT hoặc cập nhật FK có thể vướng unique và mandatory constraint. Thiết kế use case đó riêng thay vì đặt setter tùy ý và hy vọng provider tự giải quyết mọi xung đột.

## 15. Điều hướng và truy vấn là hai nhu cầu khác nhau

Đơn hướng vẫn cho phép repository truy vấn ngược bằng điều kiện, chẳng hạn tìm Course theo instructor.id.

Hai hướng hữu ích khi logic thường xuyên cần truy cập quan hệ ngược trong một graph đã được quản lý. Nhưng nó không bắt buộc cho mọi query báo cáo hoặc API danh sách.

Các lựa chọn:

| Nhu cầu | Hướng cân nhắc |
|---|---|
| Course luôn cần biết Instructor | ManyToOne đơn hướng có thể đủ |
| Cần phân trang Course của Instructor | Repository query có thể phù hợp hơn tải collection lớn |
| Invariant cần quản lý cả graph | Hai hướng với helper nhất quán |
| API chỉ cần một số trường hai bảng | Projection/DTO hoặc truy vấn phù hợp |
| Nhiều dữ liệu lazy ngoài transaction | Thiết kế fetch theo use case, không đổi mọi quan hệ sang EAGER |

Không thêm một collection lớn chỉ để thay một truy vấn có filter, sort và pagination rõ ràng.

## 16. Tác động tới JSON, equals và toString

Quan hệ hai hướng tạo vòng tham chiếu Java:

```text
Learner -> LearnerProfile -> Learner -> ...
```

Điều đó có thể gây:

- JSON serializer đi vòng nếu không có hợp đồng phù hợp.
- toString đệ quy.
- equals/hashCode kéo theo cả graph.
- Truy cập lazy ngoài ý muốn khi log hoặc serialize.

JPA không tự quyết định schema JSON của API. DTO giúp công bố đúng những trường cần dùng; các annotation JSON có mục đích khác với mappedBy.

Không tự sinh equals/hashCode hoặc toString bao trùm mọi association chỉ vì dùng Lombok tiện hơn. Ownership đúng không ngăn các lỗi ở tầng object/API.

## 17. Bảng chẩn đoán nhanh

| Dấu hiệu | Điều cần kiểm tra |
|---|---|
| FK null dù inverse đã gán | Owner đã được cập nhật chưa? |
| Object một phía đúng, phía kia null | Có dùng helper đồng bộ hai phía không? |
| mappedBy báo không tìm thấy thuộc tính | Có dùng tên cột thay tên Java không? |
| Có hai FK ngoài dự kiến | Hai phía cùng khai báo JoinColumn độc lập? |
| Transient object exception | Entity mới liên quan chưa persist và không có cascade phù hợp? |
| UNIQUE violation | Một target đang được nhiều owner 1–1 tham chiếu? |
| Save learner không lưu profile | Kiểm tra state, cascade và lưu tường minh |
| Nhiều SELECT | Fetch plan, N+1 và truy vấn; không phải tự động do ownership |
| JSON/toString đệ quy | Vòng tham chiếu hai hướng và schema API |
| Xóa một Course làm ảnh hưởng Instructor dùng chung | Cascade remove có đúng vòng đời không? |
| Test chỉ trong memory pass nhưng reload sai | Chưa flush-clear-load hoặc owner chưa đúng |

Không đổi toàn bộ quan hệ sang cascade ALL hoặc EAGER như cách sửa chung cho các dấu hiệu trên. Mỗi cơ chế giải quyết một câu hỏi khác.

## 18. Quy trình thiết kế và bài thực hành

Khi thêm một association:

1. Viết cardinality và optionality bằng ngôn ngữ nghiệp vụ.
2. Xác định bảng/cột FK và constraint cần có.
3. Chọn hướng điều hướng thật sự cần trong Java.
4. Đặt owner theo mapping đã chọn.
5. Nếu hai hướng, dùng mappedBy đúng attribute.
6. Viết helper giữ graph nhất quán.
7. Chọn cascade, fetch và xóa riêng theo use case.
8. Lưu trong transaction phù hợp.
9. Kiểm tra FK, constraint và reload mới.
10. Review API serialization và cách truy vấn.

Thực hành:

- Vẽ Course → Instructor đơn hướng.
- Bổ sung Instructor.courses như một inverse và xác nhận không cần FK thứ hai.
- Tạo cặp Learner/LearnerProfile theo ví dụ.
- Kiểm tra helper gán cả hai reference.
- Lưu, flush, clear và đọc lại.
- Thử tạo hai profile cùng learner trong database kiểm thử để hiểu UNIQUE.
- So sánh một query tìm ngược với việc thêm reference ngược vào entity.
- Liệt kê điều gì cần thay khi nghiệp vụ cho phép thay thế profile.

Các đoạn test là hướng dẫn thực hành, không phải tuyên bố đã được chạy trên môi trường của người đọc.

Cần giải thích được:

- Vì sao đơn hướng/hai hướng không phải cardinality?
- Vì sao SQL vẫn truy vấn ngược được khi object model đơn hướng?
- Vì sao aggregate root có thể là inverse side?
- Vì sao mappedBy dùng tên attribute Java?
- Vì sao chỉ sửa inverse có thể không lưu FK mong đợi?
- Vì sao owner đúng chưa đủ để object graph nhất quán?
- Vì sao cascade không quyết định ownership?
- Vì sao NOT NULL ở profile chưa buộc mọi learner có profile?

Quan hệ đúng cần thống nhất object graph, mapping sở hữu và constraint database. Tách rõ ba phần này giúp Spring Data JPA lưu liên kết theo ý định nghiệp vụ và tránh những lỗi chỉ xuất hiện sau flush hoặc lần tải tiếp theo.
