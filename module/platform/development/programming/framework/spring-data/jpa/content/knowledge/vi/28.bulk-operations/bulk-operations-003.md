# Yêu cầu giao dịch cho truy vấn thay đổi dữ liệu

Một câu lệnh cập nhật hàng loạt có thể được khai báo rất ngắn trong repository, nhưng kết quả đúng còn phụ thuộc vào giao dịch bao quanh nó. Với Spring Data JPA, `@Modifying` cho biết phải thực thi một truy vấn theo cách thay đổi dữ liệu; annotation này không tự mở transaction. Đặt nhầm ranh giới giao dịch có thể khiến câu lệnh không chạy, khiến hai bước nghiệp vụ commit riêng rẽ hoặc làm lỗi rollback chỉ xuất hiện khi tích hợp vào luồng lớn hơn.

Bài học thuộc nhóm **Thao tác hàng loạt** của Spring Data JPA. Tình huống xuyên suốt là hết hạn quyền truy cập khóa học: cập nhật nhiều `AccessGrant` bằng JPQL, giữ trạng thái trong persistence context nhất quán và kiểm tra được commit, rollback, lỗi thiếu transaction. Các ví dụ dùng Java 17, Spring Boot 3.x và `jakarta.persistence`; dự án cần Spring Data JPA, JDBC driver và một cơ sở dữ liệu kiểm thử riêng.

## 1. Ba quyết định khác nhau trong một phương thức repository

Xét khai báo sau:

```java
@Modifying
@Query("update AccessGrant g set g.status = :status where g.courseId = :courseId")
int changeStatus(@Param("courseId") Long courseId,
                 @Param("status") GrantStatus status);
```

Có ba câu hỏi cần trả lời riêng:

| Câu hỏi | Thành phần quyết định |
| --- | --- |
| Cập nhật bản ghi nào, đổi giá trị gì? | JPQL trong `@Query` |
| Phải gọi API truy vấn thay đổi dữ liệu thay vì đọc kết quả? | `@Modifying` |
| Ai mở transaction, khi nào commit hoặc rollback? | Ranh giới `@Transactional` hoặc transaction lập trình |

JPA yêu cầu transaction đang hoạt động và persistence context tham gia transaction khi thực thi `executeUpdate()`. Khi thiếu điều kiện này, API có thể ném `TransactionRequiredException`. Với Spring, ngoại lệ nhìn thấy ở ngoài repository có thể đã được bọc hoặc dịch sang hệ thống `DataAccessException`. Vì vậy, cần xem cả chuỗi nguyên nhân khi chẩn đoán. [Jakarta Persistence Query API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/query)

`@Modifying` không thay thế `@Transactional`, không tạo connection có chế độ tự commit riêng và không biến một truy vấn sai cú pháp thành câu lệnh hợp lệ. Đặt thêm annotation theo phỏng đoán có thể che vấn đề thực sự: lời gọi đang chạy ngoài transaction, gọi qua proxy không đúng hoặc tham gia một transaction có đặc tính khác mong muốn.

## 2. Vì sao `save()` chạy được nhưng một `@Query` mới lại lỗi?

Các phương thức CRUD kế thừa từ repository có cấu hình giao dịch do Spring Data JPA cung cấp. Tuy nhiên, phương thức query được khai báo thêm, bao gồm phương thức dùng `@Query`, không tự động có transaction chỉ vì nó nằm trong interface kế thừa `JpaRepository`. Phương thức `default` do ứng dụng viết cũng không nên được mặc định hiểu là một ranh giới giao dịch. [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

Ví dụ, hai dòng liên tiếp ở một lớp không có transaction:

```java
grants.save(grant);
grants.expireBefore(courseId, GrantStatus.ACTIVE, GrantStatus.EXPIRED,
                    cutoff, changedAt);
```

không có nghĩa là cả hai cùng nằm trong một transaction. `save()` có thể mở và hoàn thành transaction của nó; transaction đó kết thúc trước khi dòng thứ hai được gọi. Nếu `expireBefore()` chỉ có `@Modifying` và `@Query`, dòng thứ hai vẫn thiếu transaction.

Ngay cả khi thêm `@Transactional` riêng cho cả hai repository method, chúng vẫn có thể commit độc lập khi bên gọi không mở transaction chung. Nếu bước hai thất bại, dữ liệu từ bước một có thể đã được commit. Với một nghiệp vụ cần tính nguyên tử, transaction nên bắt đầu ở phương thức service bao trùm toàn bộ các bước liên quan.

## 3. Đặt transaction theo đơn vị công việc

Một đơn vị công việc là tập thao tác phải cùng thành công hoặc cùng bị hủy. Khi hết hạn quyền truy cập của một khóa học, service xác định điều kiện và thời điểm thay đổi; repository chỉ thực hiện câu lệnh phù hợp.

```mermaid
sequenceDiagram
    participant C as Bên gọi
    participant P as Proxy giao dịch
    participant S as GrantExpiryService
    participant R as AccessGrantRepository
    participant D as Cơ sở dữ liệu
    C->>P: expireCourse(...)
    P->>D: Bắt đầu hoặc tham gia transaction
    P->>S: Gọi phương thức service
    S->>R: expireBefore(...)
    R->>D: Flush nếu cấu hình, rồi bulk update
    D-->>R: Số entity bị cập nhật
    R-->>S: int
    S-->>P: Trả kết quả
    P->>D: Commit nếu không có lỗi
    P-->>C: Trả kết quả sau khi hoàn tất giao dịch
```

Sơ đồ mô tả lời gọi mở transaction mới. Nếu service tham gia transaction sẵn có của bên ngoài, commit cuối cùng thuộc về ranh giới bên ngoài đó. Việc một phương thức bên trong trả về bình thường chưa chứng minh toàn bộ nghiệp vụ đã commit.

### 3.1. Entity tối thiểu cho ví dụ

Mỗi lớp public dưới đây nằm trong file Java tương ứng, cùng package với ứng dụng hoặc một package được quét. Ví dụ bỏ qua API HTTP để tập trung vào tầng persistence.

```java
public enum GrantStatus {
    ACTIVE,
    EXPIRED
}
```

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "access_grant")
public class AccessGrant {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "course_id", nullable = false)
    private Long courseId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 16)
    private GrantStatus status;

    @Column(name = "valid_until", nullable = false)
    private Instant validUntil;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(nullable = false)
    private Long version;

    protected AccessGrant() {
    }

    public AccessGrant(Long courseId, Instant validUntil, Instant createdAt) {
        this.courseId = Objects.requireNonNull(courseId);
        this.validUntil = Objects.requireNonNull(validUntil);
        this.updatedAt = Objects.requireNonNull(createdAt);
        this.status = GrantStatus.ACTIVE;
    }

    public Long getId() {
        return id;
    }

    public Long getCourseId() {
        return courseId;
    }

    public GrantStatus getStatus() {
        return status;
    }

    public Instant getValidUntil() {
        return validUntil;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }

    public Long getVersion() {
        return version;
    }
}
```

`validUntil <= cutoff` là điều kiện nghiệp vụ: quyền hết hạn đúng thời điểm cắt cũng phải được xử lý. `changedAt` được truyền vào thay vì gọi đồng hồ ở từng nơi, giúp một đợt cập nhật có cùng thời điểm ghi nhận và giúp kiểm thử ổn định.

### 3.2. Repository thay đổi dữ liệu

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;

public interface AccessGrantRepository
        extends JpaRepository<AccessGrant, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        update AccessGrant g
           set g.status = :targetStatus,
               g.updatedAt = :changedAt,
               g.version = g.version + 1
         where g.courseId = :courseId
           and g.status = :sourceStatus
           and g.validUntil <= :cutoff
        """)
    int expireBefore(
        @Param("courseId") Long courseId,
        @Param("sourceStatus") GrantStatus sourceStatus,
        @Param("targetStatus") GrantStatus targetStatus,
        @Param("cutoff") Instant cutoff,
        @Param("changedAt") Instant changedAt
    );
}
```

Phương thức này chủ ý không có `@Transactional`: service ở bước tiếp theo sở hữu ranh giới. Nếu bị gọi trực tiếp ngoài transaction, nó phải bị phát hiện thay vì âm thầm trở thành một đơn vị commit riêng.

JPQL dùng tên entity và thuộc tính Java: `AccessGrant`, `courseId`, `validUntil`. Nếu chuyển sang native SQL thì phải dùng tên bảng, tên cột và cú pháp của hệ quản trị tương ứng. Yêu cầu transaction cho truy vấn thay đổi dữ liệu qua JPA vẫn cần được đáp ứng.

### 3.3. Service giữ ranh giới giao dịch

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Objects;

@Service
public class GrantExpiryService {
    private final AccessGrantRepository grants;

    public GrantExpiryService(AccessGrantRepository grants) {
        this.grants = grants;
    }

    @Transactional
    public int expireCourse(Long courseId, Instant cutoff, Instant changedAt) {
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(cutoff);
        Objects.requireNonNull(changedAt);

        return grants.expireBefore(
            courseId,
            GrantStatus.ACTIVE,
            GrantStatus.EXPIRED,
            cutoff,
            changedAt
        );
    }
}
```

Dùng `org.springframework.transaction.annotation.Transactional` trong ví dụ này. Bên gọi phải nhận service do Spring quản lý; tự tạo bằng `new GrantExpiryService(...)` không cung cấp proxy giao dịch.

Service cố định chuyển trạng thái từ `ACTIVE` sang `EXPIRED`, thay vì để bên ngoài truyền tùy ý trạng thái nguồn và đích. Điều kiện trạng thái trong `WHERE` còn giúp lần chạy lặp không cập nhật lại những quyền đã hết hạn ở lần trước. Đây là tính lặp an toàn của câu lệnh cụ thể, chưa phải bảo đảm rằng mọi tác dụng phụ khác của cả quy trình đều lặp an toàn.

### 3.4. Khi nào đặt `@Transactional` ngay trên repository?

Nếu phương thức thực sự là một thao tác độc lập, có thể khai báo:

```java
@Transactional
@Modifying
@Query("update AccessGrant g set g.status = :status where g.courseId = :courseId")
int changeStatus(@Param("courseId") Long courseId,
                 @Param("status") GrantStatus status);
```

Đây là một lựa chọn khác về hợp đồng sử dụng. Không cần thêm nó vào ví dụ service chỉ để làm cho một lời gọi trực tiếp ngoài transaction chạy được. Khi repository tham gia một transaction đang có, cấu hình bên ngoài vẫn quyết định đặc tính thực tế của giao dịch.

## 4. `readOnly`, propagation và proxy có thể đổi kết quả

### 4.1. Transaction chỉ đọc bên ngoài

Giả sử một service khác được khai báo như sau:

```java
@Transactional(readOnly = true)
public void inspectAndExpire(Long courseId, Instant cutoff, Instant changedAt) {
    expiryService.expireCourse(courseId, cutoff, changedAt);
}
```

Với propagation mặc định `REQUIRED`, phương thức `expireCourse()` tham gia transaction đang có. Annotation ghi ở phương thức bên trong không mặc nhiên nâng transaction bên ngoài thành transaction ghi.

`readOnly` là một gợi ý được truyền xuống các thành phần giao dịch; tác động cụ thể phụ thuộc transaction manager, JPA provider và cơ sở dữ liệu. Nó có thể ảnh hưởng flush mode, tối ưu dirty checking hoặc dẫn tới việc cơ sở dữ liệu từ chối ghi trong một số cấu hình. Không dùng `readOnly` làm cơ chế phân quyền ghi dữ liệu. [Spring Data JPA: read-only transactions](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)

Cách sửa đầu tiên là đưa thao tác thay đổi dữ liệu vào ranh giới transaction ghi phù hợp. Đừng thêm `REQUIRES_NEW` theo thói quen. Transaction mới có thể commit trong khi transaction gọi nó bị rollback sau đó; hành vi đó chỉ đúng khi nghiệp vụ chấp nhận tính độc lập ấy.

### 4.2. Lời gọi nội bộ cùng đối tượng

Trong chế độ proxy thông thường, một phương thức gọi trực tiếp phương thức khác trên chính đối tượng đó không đi qua proxy lần nữa:

```java
public void runExpiry(Long courseId, Instant cutoff, Instant changedAt) {
    expireCourse(courseId, cutoff, changedAt);
}
```

Nếu `runExpiry()` không có transaction, không nên trông chờ annotation trên `expireCourse()` tự mở transaction cho lời gọi nội bộ này. Có thể đặt ranh giới ở phương thức public được gọi qua bean Spring hoặc tách đơn vị công việc thành bean khác. Tương tự, việc chuyển xử lý sang luồng bất đồng bộ không tự mang theo transaction gắn với luồng hiện tại.

Trong ứng dụng có nhiều data source hoặc nhiều transaction manager, cần kiểm tra transaction được mở cho đúng persistence unit. Có một transaction ở nơi nào đó trong ứng dụng chưa đủ để chứng minh EntityManager đang thực thi câu lệnh đã tham gia đúng transaction.

## 5. Flush, clear và commit giải quyết các việc khác nhau

Trong một transaction có thể tồn tại hai trạng thái: dữ liệu trong cơ sở dữ liệu và các entity đang được quản lý trong persistence context. Truy vấn bulk tác động trực tiếp đến dữ liệu mà không lần lượt sửa các đối tượng Java đã được nạp.

| Thao tác | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| `flush()` | Đẩy thay đổi đang chờ từ persistence context thành câu lệnh SQL | Chưa có nghĩa đã commit |
| Bulk update/delete | Thực thi thay đổi theo điều kiện truy vấn | Các đối tượng đang giữ tự được đồng bộ |
| `clear()` | Tách toàn bộ entity đang được quản lý khỏi persistence context | Không bắt đầu transaction mới |
| `commit()` | Hoàn tất giao dịch thành công theo cơ chế của cơ sở dữ liệu | Không còn lỗi chỉ vì các câu SQL trước đó đã chạy |

Trong `@Modifying`, `flushAutomatically` yêu cầu flush trước khi thực thi truy vấn và `clearAutomatically` yêu cầu clear sau khi thực thi. Cả hai mặc định là `false`. [Spring Data JPA: Modifying API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/Modifying.html)

### 5.1. Vì sao ví dụ bật cả hai?

Giả sử transaction đã sửa một entity nhưng chưa flush, sau đó chạy bulk rồi clear. Nếu clear làm entity bị detach trước khi thay đổi của nó được đồng bộ, thay đổi đang chờ có thể bị mất. Bật flush trước giúp đồng bộ các thay đổi đang chờ trước khi clear.

Tuy nhiên, flush áp dụng cho persistence context liên quan, có thể bao gồm nhiều entity ngoài tập `AccessGrant` mà câu lệnh đang nhắm đến. Nó có thể phát hiện sớm vi phạm constraint từ thao tác khác trong cùng transaction. Clear cũng ảnh hưởng toàn bộ entity đang được quản lý, không chỉ những quyền vừa hết hạn.

Do đó, cấu hình này phù hợp với đơn vị công việc đã xác định rõ. Nếu một luồng dài đang giữ nhiều entity để tiếp tục thay đổi sau bulk, clear tự động có thể khiến các lần sửa sau không được dirty checking theo dõi nữa. Cần tổ chức lại luồng hoặc nạp lại dữ liệu cần sử dụng; đừng coi `clearAutomatically = true` là cấu hình vô hại cho mọi repository method.

### 5.2. Dữ liệu đã nạp có thể cũ

Giả sử `grant` đã được nạp khi còn `ACTIVE`. Sau câu lệnh bulk, biến Java đó không tự đổi thành `EXPIRED`. Nếu persistence context chưa clear, một lần tìm lại có thể trả về chính đối tượng đang được quản lý ấy. Nếu đã clear, biến cũ vẫn trỏ đến đối tượng detached có giá trị cũ; cần đọc lại để lấy trạng thái mới.

Bulk update không đồng bộ persistence context theo từng entity. Đây là đặc tính cần thiết kế cách đọc tiếp theo, không phải dấu hiệu transaction đã thất bại. [Jakarta Persistence specification, bulk update and delete](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)

Không dùng `clear()` để giải thích việc làm mới mọi loại cache. Persistence context, cache cấp hai và query cache là các tầng khác nhau; hành vi vô hiệu hóa cache còn phụ thuộc provider và cách thực thi truy vấn, đặc biệt với SQL bên ngoài JPA.

## 6. Bulk vẫn nằm trong transaction nhưng bỏ qua một số cơ chế entity

Transaction bảo đảm tính nguyên tử trong phạm vi nó quản lý. Nó không làm bulk trở thành thao tác cập nhật từng entity thông thường.

Khi chọn bulk, cần quyết định rõ:

- Các callback như `@PreUpdate`, `@PreRemove` có được nghiệp vụ trông chờ hay không.
- Thông tin auditing được cập nhật bằng câu lệnh nào, thay vì trông chờ listener chạy cho từng entity.
- Với delete, quan hệ con được xử lý bằng câu lệnh khác hoặc ràng buộc cơ sở dữ liệu nào.
- Quy tắc optimistic locking cần phát hiện xung đột theo cách nào.

Ví dụ đã đặt `updatedAt = :changedAt` và `version = version + 1` ngay trong JPQL. Bulk update bỏ qua kiểm tra optimistic locking theo từng entity mà thao tác thông thường có thể thực hiện. Tăng version giúp lần ghi sau sử dụng version cũ có cơ hội bị phát hiện là xung đột; nó không tương đương với kiểm tra `WHERE version = :expectedVersion` cho mỗi bản ghi ngay trong đợt bulk. [Jakarta Persistence: CriteriaUpdate](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/CriteriaUpdate.html)

Nếu yêu cầu nghiệp vụ là kiểm tra quy tắc, gọi callback và xác minh version riêng cho từng entity, cân nhắc nạp và sửa entity theo từng nhóm với batching phù hợp. Tiết kiệm số câu SQL không phải tiêu chí duy nhất để chọn bulk.

Cũng cần phân biệt phương thức delete suy diễn từ tên với truy vấn delete bulk khai báo bằng `@Query`: cách thực thi và tác động đến lifecycle có thể khác nhau. [Spring Data JPA: modifying queries and derived delete queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

## 7. Đọc đúng số lượng trả về và hành vi rollback

Phương thức `@Modifying` thường trả `int` để nhận số lượng cập nhật/xóa, hoặc `void` nếu không cần con số đó. Với JPQL, cần hiểu đây là kết quả thực thi theo ngữ nghĩa JPA, không phải một cam kết chung rằng chỉ có đúng một câu SQL vật lý; mapping, chẳng hạn kế thừa qua nhiều bảng, có thể dẫn tới cách thực thi phức tạp hơn.

Giả sử `expireBefore()` trả về `2`:

1. Hai entity khớp điều kiện của câu lệnh đã được xử lý tại thời điểm thực thi.
2. Transaction vẫn có thể chưa commit.
3. Một câu lệnh sau đó hoặc chính bước commit vẫn có thể thất bại.
4. Nếu transaction rollback, không được ghi nhận `2` như số thay đổi bền vững đã hoàn tất.

Giá trị `0` cũng có thể hoàn toàn hợp lệ: không còn quyền đang hoạt động nào đến hạn. Nếu nghiệp vụ yêu cầu phải có ít nhất một bản ghi, service phải chuyển điều kiện đó thành quyết định rõ ràng. Không mặc định ném lỗi cho mọi câu lệnh trả `0`.

Theo quy tắc mặc định của Spring, exception dạng runtime và `Error` thường làm transaction rollback; checked exception cần quy tắc rollback phù hợp nếu muốn có cùng hành vi. Khi viết quy tắc riêng, chọn exception thể hiện đúng thất bại nghiệp vụ thay vì mở rộng vô tội vạ. Cấu hình rollback ở ranh giới giao dịch phải được xem cùng với cách bên gọi xử lý ngoại lệ.

Một lỗi phổ biến là bắt exception trong phương thức giao dịch rồi trả một giá trị trông như thành công:

```java
try {
    // bulk update và các bước tiếp theo
} catch (RuntimeException ex) {
    return 0;
}
```

Không thể suy ra rằng transaction còn commit được hoặc rollback đã hoàn tất. Một lỗi persistence có thể đã đánh dấu rollback-only; kết quả cuối cùng có thể là một exception khác khi hoàn tất transaction. Chỉ xử lý ngoại lệ ở mức có đủ ngữ cảnh, giữ nguyên nguyên nhân và để bên gọi biết nghiệp vụ thất bại. Muốn retry, thường phải kết thúc transaction lỗi rồi bắt đầu lần thử mới ở ranh giới thích hợp.

## 8. Kiểm thử transaction mà không vô tình che lỗi

Một test tự động được bao quanh bởi transaction có thể khiến repository chạy thành công dù service thiếu `@Transactional`. Đặc biệt, `@DataJpaTest` mặc định có transaction nên không đủ để chứng minh ranh giới giao dịch production đã đúng.

Với bài này, ba kiểm tra quan trọng là:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Gọi repository modifying trực tiếp, ngoài transaction | Có lỗi thiếu transaction |
| Gọi service qua bean Spring | Hai quyền đến hạn được cập nhật và commit |
| Service tham gia transaction ngoài, rồi bên ngoài ném lỗi | Toàn bộ thay đổi bulk bị rollback |

Đoạn test dưới đây dùng `@SpringBootTest` và chủ động không mở transaction bao quanh từng test. Fixture được tạo và xóa bằng `TransactionTemplate` để có các commit riêng; test rollback dùng một transaction tường minh khác. Chỉ chạy trên cơ sở dữ liệu kiểm thử được cô lập, với schema dành cho test. Không dùng bộ test ghi dữ liệu này trên cơ sở dữ liệu vận hành.

```java
import jakarta.persistence.TransactionRequiredException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class GrantExpiryTransactionTest {
    private static final Long COURSE = 51001L;
    private static final Long OTHER_COURSE = 51002L;
    private static final Instant CUTOFF =
        Instant.parse("2025-01-15T00:00:00Z");
    private static final Instant CHANGED_AT =
        Instant.parse("2025-01-15T00:00:05Z");

    @Autowired
    AccessGrantRepository grants;

    @Autowired
    GrantExpiryService service;

    @Autowired
    PlatformTransactionManager transactionManager;

    TransactionTemplate transactions;
    List<Long> ids = List.of();

    @BeforeEach
    void createCommittedFixtures() {
        transactions = new TransactionTemplate(transactionManager);
        ids = transactions.execute(status -> {
            Instant createdAt = CUTOFF.minusSeconds(86400);
            List<AccessGrant> fixtures = grants.saveAll(List.of(
                new AccessGrant(COURSE, CUTOFF.minusSeconds(1), createdAt),
                new AccessGrant(COURSE, CUTOFF, createdAt),
                new AccessGrant(COURSE, CUTOFF.plusSeconds(1), createdAt),
                new AccessGrant(OTHER_COURSE, CUTOFF.minusSeconds(1), createdAt)
            ));
            grants.flush();
            return fixtures.stream().map(AccessGrant::getId).toList();
        });
    }

    @AfterEach
    void deleteCommittedFixtures() {
        transactions.executeWithoutResult(status ->
            grants.deleteAllByIdInBatch(ids)
        );
    }

    @Test
    void repositoryRequiresAnExistingTransaction() {
        assertThatThrownBy(() -> grants.expireBefore(
            COURSE, GrantStatus.ACTIVE, GrantStatus.EXPIRED,
            CUTOFF, CHANGED_AT
        )).satisfies(error ->
            assertThat(hasCause(error, TransactionRequiredException.class))
                .isTrue()
        );

        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.ACTIVE);
    }

    @Test
    void serviceCommitsOnlyMatchingGrants() {
        int changed = service.expireCourse(COURSE, CUTOFF, CHANGED_AT);

        assertThat(changed).isEqualTo(2);
        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.EXPIRED);
        assertThat(statusOf(ids.get(1))).isEqualTo(GrantStatus.EXPIRED);
        assertThat(statusOf(ids.get(2))).isEqualTo(GrantStatus.ACTIVE);
        assertThat(statusOf(ids.get(3))).isEqualTo(GrantStatus.ACTIVE);
    }

    @Test
    void outerFailureRollsBackTheBulkUpdate() {
        assertThatThrownBy(() ->
            transactions.executeWithoutResult(status -> {
                int changed = service.expireCourse(COURSE, CUTOFF, CHANGED_AT);
                assertThat(changed).isEqualTo(2);
                throw new IllegalStateException("failure after bulk");
            })
        ).isInstanceOf(IllegalStateException.class)
         .hasMessage("failure after bulk");

        assertThat(statusOf(ids.get(0))).isEqualTo(GrantStatus.ACTIVE);
        assertThat(statusOf(ids.get(1))).isEqualTo(GrantStatus.ACTIVE);
    }

    private GrantStatus statusOf(Long id) {
        return transactions.execute(status ->
            grants.findById(id).orElseThrow().getStatus()
        );
    }

    private static boolean hasCause(Throwable error, Class<?> type) {
        for (Throwable current = error;
             current != null;
             current = current.getCause()) {
            if (type.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Trong test đầu, `flushAutomatically = true` có thể khiến lỗi xuất hiện ngay ở bước flush, trước khi câu bulk được gửi đi. Điều cần xác minh vẫn là hợp đồng: phương thức repository này cần transaction của bên gọi. Không cố định một tên exception wrapper của Spring khi nguyên nhân JPA mới là điều muốn kiểm tra.

Test commit đọc lại bằng những transaction mới sau khi service đã trả về. Nó không dựa vào trạng thái của đối tượng fixture cũ. Test rollback cũng đọc sau khi transaction bị hủy; việc đã nhận `changed == 2` bên trong không đủ để kết luận dữ liệu được lưu bền vững.

Hai mã khóa học cố định chỉ phù hợp với cơ sở dữ liệu test sạch và fixture không chạy chồng lên nhau. Nếu chạy song song, tạo khóa phân biệt cho từng test và dọn theo ID đã tạo. Nên thực thi thêm trên cùng loại cơ sở dữ liệu với production khi cần kiểm tra khóa, timeout, native SQL hoặc các đặc tính giao dịch riêng của hệ quản trị.

## 9. Kích thước transaction là một quyết định vận hành

Một câu bulk ngắn vẫn có thể thay đổi hàng triệu dòng. Transaction lớn có thể giữ khóa lâu, tạo nhiều log giao dịch, tăng thời gian rollback và làm các luồng khác chờ. Không suy ra rằng dùng bulk thì mọi chi phí giao dịch đều nhỏ.

Khi cần chia nhỏ công việc, phải xác định lại bảo đảm nghiệp vụ:

- Một transaction cho toàn bộ đợt: dễ diễn đạt tất cả hoặc không gì, nhưng phạm vi khóa và thời gian hoàn tất có thể lớn.
- Mỗi nhóm ID một transaction: giảm phạm vi từng lần commit, nhưng một phần công việc có thể đã hoàn tất khi nhóm sau thất bại.
- Chạy lại từ checkpoint: cần lưu tiến độ phù hợp và giữ điều kiện cập nhật có khả năng chạy lặp an toàn.

JPQL bulk update không có một cú pháp `LIMIT` hay tham số `Pageable` phổ quát để tự cắt số bản ghi cập nhật. Có thể chọn một nhóm ID theo thứ tự ổn định rồi cập nhật theo nhóm đó, đồng thời kiểm tra lại điều kiện trạng thái trong câu update. Thiết kế cụ thể còn phải xử lý dữ liệu thay đổi trong lúc lựa chọn và cập nhật, cùng giới hạn số tham số của cơ sở dữ liệu.

Transaction không tự giải quyết mọi tranh chấp giữa hai tiến trình cùng hết hạn quyền. Với câu lệnh có điều kiện `status = ACTIVE`, lần thực thi sau có thể trả `0` vì tiến trình khác đã cập nhật trước. Nếu sau đó phát thông báo hoặc tạo sự kiện, phải thiết kế cách liên kết tác dụng phụ với commit của dữ liệu, chẳng hạn ghi bản ghi outbox trong cùng đơn vị công việc. Không gửi thông báo thành công chỉ dựa vào con số trả về trước commit.

Một ghi chú riêng cho native SQL: DDL như `ALTER TABLE` có quy tắc commit/rollback tùy hệ quản trị. Thêm `@Modifying` và `@Transactional` không làm mọi DDL có thể rollback như DML. Các ví dụ trong bài tập trung vào cập nhật dữ liệu bằng JPQL.

## 10. Chẩn đoán lỗi theo ranh giới thực thi

| Dấu hiệu | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `TransactionRequiredException` | Không có transaction hoặc EntityManager chưa tham gia đúng transaction | Kiểm tra bean được gọi, proxy, transaction manager và phương thức ngoài cùng |
| `save()` thành công nhưng bulk lỗi | Transaction của `save()` đã kết thúc trước lời gọi bulk | Đặt transaction cho đơn vị công việc ở service |
| Chạy trong test được, gọi thực tế lỗi | Transaction của test che việc thiếu ranh giới production | Thêm test gọi service ngoài transaction của test |
| Dữ liệu đọc lại vẫn cũ | Đang quan sát entity cũ trong persistence context hoặc biến detached | Xác định lúc clear và đọc lại bằng ngữ cảnh phù hợp |
| Lệnh trả số lượng dương nhưng dữ liệu không đổi sau cùng | Transaction ngoài rollback hoặc commit thất bại | Xem kết quả hoàn tất transaction và exception gốc |
| Inner method có `@Transactional` nhưng không hiệu lực | Self-invocation, tự tạo bean hoặc gọi ở luồng khác | Đưa ranh giới vào lời gọi qua bean Spring phù hợp |
| Ghi trong luồng được khai báo chỉ đọc | Transaction `readOnly` ngoài cùng đang được tái sử dụng | Sửa ranh giới đọc/ghi theo nghiệp vụ |
| Đợt cập nhật gây chờ lâu | Tập bản ghi lớn, thiếu index phù hợp, cạnh tranh khóa | Phân tích kế hoạch thực thi và thiết kế kích thước transaction |

Khi phân tích log, ghép thời điểm bắt đầu transaction, câu SQL, exception đầu tiên và thời điểm commit/rollback. Không chỉ tìm một dòng `UPDATE` rồi kết luận nghiệp vụ thành công. Tránh ghi toàn bộ tham số nhạy cảm vào log chỉ để xác định transaction có tồn tại.

## 11. Bài tập áp dụng

1. Giữ repository không có `@Transactional`, tạm bỏ annotation ở service và chạy lời gọi ngoài transaction. Xác định exception gốc, sau đó khôi phục ranh giới đúng.
2. Thêm một thao tác lưu bản ghi thống kê sau bulk trong cùng service. Cho thao tác này thất bại và kiểm tra cả hai phần dữ liệu đều rollback.
3. Nạp một `AccessGrant` trước khi gọi bulk trong cùng transaction, quan sát biến đã nạp và bản ghi được đọc lại sau clear. Giải thích vì sao hai đối tượng có thể khác trạng thái.
4. Thử lời gọi từ transaction chỉ đọc bên ngoài trên cơ sở dữ liệu kiểm thử. Ghi lại hành vi thực tế của cấu hình đang dùng, không suy rộng kết quả của một provider cho mọi môi trường.
5. Thiết kế xử lý theo nhóm cho một triệu quyền truy cập. Nêu rõ phạm vi mỗi commit, cách tiếp tục sau lỗi và điều kiện bảo vệ khi chạy lại.

Khi giải thích thiết kế, hãy chỉ ra nơi sở hữu transaction, ai quyết định commit cuối cùng, trạng thái nào đang nằm trong persistence context và kết quả nào chỉ có thể xác nhận sau khi hoàn tất giao dịch. Bốn điểm đó giúp một câu bulk ngắn trở thành một phần đáng tin cậy của tầng truy cập dữ liệu.