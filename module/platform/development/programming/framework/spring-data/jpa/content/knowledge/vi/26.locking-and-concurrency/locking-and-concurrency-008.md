# Cập nhật nguyên tử bằng điều kiện nghiệp vụ và kiểm tra số dòng

Khi nhiều request cùng đăng ký một lớp học, một đoạn code “đọc số chỗ, kiểm tra rồi ghi lại” có thể dùng dữ liệu đã cũ. Đặt `@Transactional` quanh đoạn code đó chưa tự chứng minh lớp học không bị nhận quá số chỗ.

Với một số quy tắc nằm trên cùng một hàng dữ liệu, có thể đưa điều kiện nghiệp vụ vào ngay câu UPDATE. Database vừa kiểm tra điều kiện vừa thay đổi giá trị trong cùng thao tác; ứng dụng sử dụng **số dòng cập nhật** để biết thao tác có được chấp nhận hay không.

Bài học sử dụng Spring Data JPA trong ứng dụng Spring Boot 3, Java 17 và `jakarta.persistence`. Ví dụ chính là giữ chỗ cho một lớp học; phần giải thích đồng thời dùng PostgreSQL ở isolation Read Committed để có một cơ chế database cụ thể.

## 1. Vấn đề của đọc trước rồi ghi

Giả sử lớp học còn một chỗ. Hai request cùng thực hiện:

```java
CourseOffering offering = repository.findById(id)
    .orElseThrow();

if (offering.getRemainingSeats() >= quantity) {
    // Trừ quantity rồi lưu lại.
}
```

Một lịch thực thi có thể xảy ra:

| Thời điểm | Request A | Request B |
| --- | --- | --- |
| 1 | Đọc còn 1 chỗ | |
| 2 | | Đọc còn 1 chỗ |
| 3 | Kiểm tra đủ chỗ | |
| 4 | | Kiểm tra đủ chỗ |
| 5 | Ghi kết quả và báo thành công | |
| 6 | | Ghi kết quả và báo thành công |

Nếu không có cơ chế kiểm soát cạnh tranh phù hợp, cả hai có thể được báo thành công dù chỉ có một chỗ. Việc giá trị cuối cùng là 0 không chứng minh đúng: hai lượt chấp nhận nhưng chỉ một lần giảm chỗ là một dạng mất cập nhật.

Có nhiều cách giải quyết, như optimistic locking, pessimistic locking hoặc isolation thích hợp. Bài này tập trung vào **conditional update**: đổi trạng thái chỉ khi điều kiện vẫn đúng tại thao tác cập nhật.

## 2. Đưa kiểm tra và thay đổi vào một UPDATE

Ý tưởng SQL:

```sql
update course_offerings
set remaining_seats = remaining_seats - :quantity,
    version = version + 1
where id = :offeringId
  and open_for_registration = true
  and :quantity > 0
  and remaining_seats >= :quantity;
```

Hai phần có vai trò khác nhau:

- `SET` mô tả phép biến đổi dựa trên giá trị tại database.
- `WHERE` mô tả điều kiện để phép biến đổi được phép xảy ra.

Không lấy giá trị `remainingSeats` đã đọc ở Java rồi gửi một giá trị tuyệt đối cũ:

```sql
-- Dễ dùng dữ liệu đã cũ nếu giá trị này do Java tính từ lần đọc trước.
set remaining_seats = :previousValueMinusQuantity
```

Trong câu UPDATE đúng, phép trừ dùng chính giá trị hàng mà database cập nhật. Điều kiện đủ chỗ nằm cùng câu lệnh đó.

```text
Request
   |
   v
UPDATE có điều kiện
   |
   +-- 1 dòng -> thao tác được chấp nhận trong transaction
   |
   +-- 0 dòng -> không có hàng thỏa điều kiện
   |
   +-- exception -> lỗi thực thi, không phải kết quả nghiệp vụ 0 dòng
```

“Số dòng bằng 1” chưa có nghĩa transaction đã commit. Nếu những bước sau thất bại và transaction rollback, lần giảm chỗ cũng phải bị hủy.

## 3. Mô hình dữ liệu của ví dụ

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
@Table(name = "course_offerings")
public class CourseOffering {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private int capacity;

    @Column(name = "remaining_seats", nullable = false)
    private int remainingSeats;

    @Column(
        name = "open_for_registration",
        nullable = false
    )
    private boolean openForRegistration;

    @Version
    @Column(nullable = false)
    private Long version;

    protected CourseOffering() {
    }

    public CourseOffering(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "Sức chứa phải lớn hơn 0"
            );
        }

        this.capacity = capacity;
        this.remainingSeats = capacity;
        this.openForRegistration = true;
    }

    public Long getId() {
        return id;
    }

    public int getCapacity() {
        return capacity;
    }

    public int getRemainingSeats() {
        return remainingSeats;
    }

    public boolean isOpenForRegistration() {
        return openForRegistration;
    }

    public Long getVersion() {
        return version;
    }
}
```

Các hàng đã lưu phải có version không null. Trong dự án dùng migration quản lý schema, hãy tạo cột và constraint tương ứng thay vì chỉ trông chờ annotation tự sửa schema.

Có thể bổ sung constraint ở database:

```sql
alter table course_offerings
add constraint ck_course_offering_seats
check (
    capacity > 0
    and remaining_seats >= 0
    and remaining_seats <= capacity
);
```

Đây là SQL minh họa cần đưa vào migration phù hợp với database. Constraint giữ invariant cho cả những đường ghi khác; conditional update giúp thực hiện đúng một thao tác nghiệp vụ cụ thể.

Không dùng một CHECK đơn giản trên một hàng để suy rằng đã kiểm soát mọi quy tắc đếm đăng ký ở nhiều bảng.

## 4. Repository trả về số dòng cập nhật

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface CourseOfferingRepository
        extends JpaRepository<CourseOffering, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Transactional
    @Query("""
        update CourseOffering o
        set o.remainingSeats =
                o.remainingSeats - :quantity,
            o.version = o.version + 1
        where o.id = :offeringId
          and o.openForRegistration = true
          and :quantity > 0
          and o.remainingSeats >= :quantity
        """)
    int tryReserveSeats(
        @Param("offeringId") Long offeringId,
        @Param("quantity") int quantity
    );
}
```

Đây là JPQL nên dùng tên entity và thuộc tính Java: `CourseOffering`, `remainingSeats` và `openForRegistration`. Câu SQL ở phần trước dùng tên bảng/cột để minh họa ý tưởng database.

Các annotation giải quyết những việc riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `@Query` | Cung cấp câu JPQL |
| `@Modifying` | Thực hiện query dưới dạng thay đổi dữ liệu |
| `@Transactional` | Cung cấp phạm vi giao dịch khi method được gọi độc lập |
| `@Param` | Bind giá trị, không nối chuỗi do người gọi gửi |

Method trả `int` để ứng dụng kiểm tra kết quả UPDATE. Đây là cách khai báo modifying query được Spring Data JPA hỗ trợ. [Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.modifying-queries).

`@Modifying` không tự thay thế `@Transactional`. Nếu dùng ranh giới transaction ở service, method này tham gia transaction ngoài theo propagation mặc định.

## 5. Chuyển số dòng thành kết quả nghiệp vụ

Một service tối giản:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SeatReservationService {

    private final CourseOfferingRepository repository;

    public SeatReservationService(
            CourseOfferingRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(Long offeringId, int quantity) {
        if (offeringId == null) {
            throw new IllegalArgumentException(
                "offeringId không được null"
            );
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Số chỗ cần giữ phải lớn hơn 0"
            );
        }

        int updated = repository.tryReserveSeats(
            offeringId,
            quantity
        );

        if (updated == 0) {
            throw new ReservationRejectedException(
                "Không thể giữ chỗ theo điều kiện hiện tại"
            );
        }

        if (updated != 1) {
            throw new IllegalStateException(
                "Số dòng cập nhật không hợp lệ: " + updated
            );
        }
    }
}
```

Exception nghiệp vụ:

```java
package com.example.learning;

public class ReservationRejectedException
        extends RuntimeException {

    public ReservationRejectedException(String message) {
        super(message);
    }
}
```

Do điều kiện theo khóa chính, kỳ vọng chỉ có 0 hoặc 1 hàng phù hợp. Nhánh `updated != 1` bảo vệ hợp đồng nếu sau này query bị sửa sai.

Nếu method chỉ trả boolean, hãy chuyển từ số dòng sau khi đã xác minh hợp đồng một hàng. Không bỏ qua số dòng rồi mặc định thành công vì query không ném exception.

### Tại sao kiểm tra quantity ở cả hai nơi?

Service từ chối input sai với thông báo rõ ràng. Điều kiện `:quantity > 0` trong UPDATE còn giữ cho phép biến đổi không biến thành “trừ một số âm” khi có đường gọi khác.

Không nên chỉ dùng `remainingSeats >= quantity`: với quantity âm, điều kiện đó có thể đúng và phép trừ làm tăng số chỗ.

Nếu thiết kế cho phép gọi repository trực tiếp, hợp đồng của tầng persistence vẫn cần bảo vệ phép biến đổi.

## 6. 0 dòng có ý nghĩa gì?

`updated == 0` có thể do:

- Không có offering với ID đó.
- Offering đã đóng đăng ký.
- Không đủ chỗ cho quantity.
- Quantity không hợp lệ đối với điều kiện SQL.

Nó không tự nói chính xác nhánh nào đã thất bại.

Không nên trả thông báo “hết chỗ” cho mọi kết quả 0 nếu API cần phân biệt offering không tồn tại hoặc đã đóng. Có thể đọc thêm dữ liệu để phục vụ thông báo, nhưng một SELECT sau đó chỉ phản ánh trạng thái ở thời điểm đọc; dữ liệu có thể tiếp tục thay đổi.

Điều quyết định thành công của thao tác giữ chỗ vẫn là kết quả UPDATE. Một SELECT kiểm tra trước có thể hỗ trợ trải nghiệm người dùng, nhưng không được dùng thay cho điều kiện trong UPDATE.

Có hệ thống cố ý dùng một kết quả từ chối chung để giữ hợp đồng đơn giản. Việc phân loại 0 dòng thành lỗi API nào là quyết định nghiệp vụ, không phải thông tin database tự cung cấp qua một con số.

## 7. Cơ chế dưới cạnh tranh: lấy PostgreSQL làm ví dụ

Với PostgreSQL Read Committed, một UPDATE gặp hàng đang được transaction khác cập nhật có thể phải đợi. Nếu transaction trước commit, PostgreSQL kiểm tra lại điều kiện của câu lệnh trên phiên bản hàng đã cập nhật. [PostgreSQL: Read Committed Isolation](https://www.postgresql.org/docs/16/transaction-iso.html).

Giả sử còn một chỗ, hai request đều yêu cầu một:

| Bước | Transaction A | Transaction B |
| --- | --- | --- |
| 1 | UPDATE tìm thấy hàng đủ chỗ | |
| 2 | Trừ còn 0, chưa commit | UPDATE gặp hàng đang bị cập nhật |
| 3 | Commit | Tiếp tục sau khi A hoàn tất |
| 4 | | Điều kiện remainingSeats >= 1 không còn đúng |
| 5 | Nhận 1 dòng | Nhận 0 dòng |

Nếu A rollback, B có thể tiếp tục với giá trị vẫn còn chỗ và thành công.

Đây là giải thích cho database và isolation cụ thể, không phải cam kết mọi hệ quản trị luôn trả đúng cùng kiểu kết quả. Ở isolation khác hoặc dưới các xung đột khác, có thể xuất hiện serialization failure, deadlock hoặc lock timeout.

**Một câu UPDATE nguyên tử không có nghĩa không sử dụng lock.** Database vẫn sử dụng cơ chế đồng thời của nó để bảo đảm thao tác. Bạn tránh tách việc kiểm tra và ghi thành hai quyết định ở ứng dụng, không loại bỏ mọi chờ đợi.

## 8. Số dòng là kết quả thực thi, không phải mọi ý nghĩa nghiệp vụ

Trong PostgreSQL, UPDATE có thể tính cả hàng khớp mà giá trị gán không thay đổi; trigger cũng có thể ảnh hưởng số dòng thực tế được cập nhật. [PostgreSQL UPDATE: Outputs](https://www.postgresql.org/docs/17/sql-update.html).

Ví dụ của bài giảm quantity dương và tăng version, nên một hàng được chấp nhận có thay đổi rõ ràng. Tuy vậy, khi áp dụng kỹ thuật sang query khác, cần xem:

- Query có thể gán lại đúng giá trị cũ không?
- Có trigger can thiệp không?
- Driver/database trả số hàng theo ngữ nghĩa nào?
- Điều kiện có bảo đảm tối đa một hàng không?
- Đối tượng JPA có mapping inheritance hoặc cơ chế khiến số entity và SQL row khác nhau không?

Không dùng quy tắc “count = 1 nghĩa là có thay đổi nghiệp vụ mới” cho mọi UPDATE tùy ý. Hãy thiết kế câu lệnh để số dòng phản ánh đúng điều bạn muốn biết.

## 9. Bulk update không tự đồng bộ persistence context

JPQL UPDATE ở đây là bulk operation dù điều kiện chỉ nhắm một ID. Nó tác động trực tiếp lên database theo query, không đi qua quy trình thay đổi từng entity managed thông thường.

Ví dụ dễ sai:

```java
CourseOffering old = repository.findById(id)
    .orElseThrow();

repository.tryReserveSeats(id, 1);

// old không tự được cập nhật remainingSeats theo bulk query.
int value = old.getRemainingSeats();
```

Các tùy chọn trong repository của bài giải quyết một phần vòng đời context:

| Tùy chọn | Tác động |
| --- | --- |
| `flushAutomatically = true` | Flush các thay đổi đang chờ trước query |
| `clearAutomatically = true` | Clear persistence context sau query |

Clear làm entity đã giữ trước đó bị detached; biến `old` vẫn trỏ đến object cũ nhưng object không tự có dữ liệu mới. Muốn đọc trạng thái sau cập nhật, cần tải lại theo context phù hợp.

Cả flush và clear áp dụng lên persistence context liên quan, không chỉ offering. Vì thế không nên thêm chúng vào mọi query một cách máy móc. Đơn vị công việc cần biết các entity khác có thể bị flush hoặc detached.

Một thiết kế tốt thường thực hiện conditional update trong một transaction ngắn và tránh tải offering trước nếu không cần. Điều đó giảm cơ hội trộn trạng thái managed cũ với bulk update.

Bulk operations cũng không tự thực hiện đầy đủ lifecycle callback/entity auditing như sửa entity từng instance. Nếu cần trường cập nhật thời gian, người thực hiện hoặc sự kiện nghiệp vụ, hãy xử lý chúng rõ ràng theo hợp đồng.

## 10. Vì sao câu query tự tăng version?

JPA bulk update bỏ qua kiểm tra optimistic locking tự động thông thường và không đồng bộ persistence context. Nếu cần bảo vệ sự tương tác với các đường ghi dùng `@Version`, ứng dụng phải xử lý version có chủ đích. [Jakarta Persistence 3.1: Bulk Update and Delete Operations](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1#_bulk_update_and_delete_operations).

Ví dụ đã dùng:

```jpql
set o.remainingSeats = o.remainingSeats - :quantity,
    o.version = o.version + 1
```

Việc tăng version giúp một entity cũ được tải trước đó không âm thầm ghi đè thay đổi này khi được cập nhật qua cơ chế version của JPA.

Tuy nhiên, query chính không có:

```jpql
and o.version = :expectedVersion
```

nên nó **không** yêu cầu người gọi đang giữ đúng version cũ cụ thể. Quyết định chấp nhận ở đây dựa trên trạng thái hiện tại: mở đăng ký và còn đủ chỗ.

Đây là hai hợp đồng khác nhau:

| Hợp đồng | Điều kiện |
| --- | --- |
| Giữ chỗ nếu hiện còn đủ | Điều kiện nghiệp vụ trên số chỗ hiện tại |
| Chỉ đổi nếu bản dữ liệu chưa thay từ lúc người gọi đọc | Thêm expectedVersion |

Nếu cần compare-and-set theo version:

```sql
update course_offerings
set remaining_seats = remaining_seats - :quantity,
    version = version + 1
where id = :offeringId
  and version = :expectedVersion
  and open_for_registration = true
  and :quantity > 0
  and remaining_seats >= :quantity;
```

Kết quả 0 khi đó còn có thể do stale version. Query tự viết không tự ném OptimisticLockException chỉ vì điều kiện version không khớp; ứng dụng phải kiểm tra số dòng và chuyển thành kết quả xung đột phù hợp.

Không sửa version của một entity managed bằng setter chỉ để mô phỏng kỹ thuật này. Cập nhật version trong bulk statement là một ngữ cảnh khác với để ứng dụng tùy ý đổi field `@Version` trên object.

## 11. Một UPDATE nguyên tử chưa hoàn tất cả use case đăng ký

Giảm số chỗ có thể chỉ là một bước của việc tạo đăng ký:

```text
Bắt đầu transaction
    |
Conditional UPDATE giữ chỗ
    |
Kiểm tra đúng 1 dòng
    |
Tạo bản ghi đăng ký hoặc reservation
    |
Commit cả hai thay đổi
```

Nếu bước tạo đăng ký thất bại, transaction phải rollback cả lần giảm chỗ. Nếu UPDATE tự commit rồi bước insert chạy trong một transaction khác, ứng dụng có thể mất chỗ mà không có đăng ký.

Đặt transaction ở service bao trùm use case khi các thao tác dùng cùng tài nguyên/transaction manager. Trong ví dụ `SeatReservationService`, có thể bổ sung bước ghi đăng ký sau kiểm tra row count bên trong cùng method.

Quy tắc chống trùng, như một học viên chỉ có một đăng ký cho offering, cần unique constraint phù hợp. Kiểm tra bằng `exists` trước insert không tự loại bỏ race giữa hai request.

Nếu nghiệp vụ liên quan nhiều hàng, nhiều offering hoặc tổng quota trên nhiều bảng, một điều kiện trên một hàng chưa bảo đảm tất cả invariant. Cần thiết kế thêm thứ tự cập nhật, lock, constraint, isolation hoặc một mô hình dữ liệu phù hợp.

## 12. Atomic update không làm request idempotent

Gọi cùng request hai lần:

```text
Lần 1: giảm 1 chỗ, commit
Lần 2: lại giảm 1 chỗ nếu vẫn còn đủ
```

Câu UPDATE có thể đúng về tính nguyên tử trong cả hai lần nhưng ứng dụng vẫn giữ chỗ hai lần cho một ý định.

Đây là vấn đề riêng: idempotency. Có thể cần request key, bản ghi command/reservation có unique constraint và cơ chế trả lại kết quả của lần xử lý trước.

Đặc biệt, khi client timeout sau lúc server có thể đã commit, không được giả định thao tác chưa xảy ra rồi retry vô điều kiện. Ứng dụng cần biết retry là một yêu cầu mới hay là đọc lại kết quả của cùng command.

Cũng phân biệt:

| Kết quả | Cách suy nghĩ |
| --- | --- |
| 0 dòng do điều kiện không đạt | Kết quả nghiệp vụ, không phải lỗi tạm thời mặc định |
| Deadlock hoặc serialization failure | Có thể cần retry có giới hạn trong transaction mới |
| Timeout khi chưa biết commit | Cần chiến lược đối chiếu/idempotency |
| Input sai | Sửa input, không retry |

Không retry tiếp bên trong một transaction đã bị lỗi và đánh dấu rollback-only. Việc retry phải bao lại đơn vị công việc phù hợp.

## 13. Áp dụng cho chuyển trạng thái

Kỹ thuật này không chỉ dùng cho số lượng.

Ví dụ chuyển đăng ký từ PENDING sang CONFIRMED:

```sql
update registrations
set status = 'CONFIRMED',
    version = version + 1
where id = :registrationId
  and status = 'PENDING';
```

- Một dòng: transition từ trạng thái yêu cầu đã được áp dụng trong transaction.
- Không dòng: bản ghi có thể không tồn tại hoặc đã không còn PENDING.

Điều kiện trạng thái cũ ngăn hai command cùng xem mình là người thực hiện transition lần đầu. Nhưng nếu API muốn coi lần gọi lặp “đã CONFIRMED” là thành công idempotent, cần kiểm tra và diễn giải thêm theo hợp đồng.

Nếu chuyển trạng thái còn phải tạo audit hoặc outbox, ghi chúng cùng transaction. Không phát tác động bên ngoài chỉ dựa trên một SELECT trước đó nói trạng thái là PENDING.

## 14. Kiểm chứng cạnh tranh bằng hai transaction độc lập

Một test tuần tự “giảm 1 rồi giảm tiếp” chỉ kiểm tra điều kiện query, chưa kiểm tra cạnh tranh. Cần ít nhất hai thread, mỗi thread có transaction riêng.

Ví dụ sau giả định đã cấu hình **database PostgreSQL riêng cho test**, cùng entity/repository ở trên. `replace = NONE` giữ datasource test đã cấu hình thay vì tự thay bằng database nhúng.

```java
package com.example.learning;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc
    .AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa
    .DataJpaTest;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class AtomicReservationConcurrencyTest {

    @Autowired
    CourseOfferingRepository repository;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Test
    void onlyOneTransactionReservesTheLastSeat()
            throws Exception {

        Long offeringId = repository
            .save(new CourseOffering(1))
            .getId();

        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Integer> attempt = () -> {
            ready.countDown();

            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Không nhận được tín hiệu bắt đầu"
                );
            }

            TransactionTemplate transaction =
                new TransactionTemplate(transactionManager);

            transaction.setIsolationLevel(
                TransactionDefinition.ISOLATION_READ_COMMITTED
            );

            return transaction.execute(status ->
                repository.tryReserveSeats(offeringId, 1)
            );
        };

        try {
            Future<Integer> first = pool.submit(attempt);
            Future<Integer> second = pool.submit(attempt);

            assertThat(
                ready.await(5, TimeUnit.SECONDS)
            ).isTrue();

            start.countDown();

            Integer firstResult =
                first.get(15, TimeUnit.SECONDS);

            Integer secondResult =
                second.get(15, TimeUnit.SECONDS);

            assertThat(
                java.util.List.of(
                    firstResult,
                    secondResult
                )
            ).containsExactlyInAnyOrder(1, 0);

            CourseOffering reloaded =
                repository.findById(offeringId)
                    .orElseThrow();

            assertThat(reloaded.getRemainingSeats())
                .isZero();
        } finally {
            start.countDown();

            pool.shutdownNow();

            if (!pool.awaitTermination(
                    10,
                    TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Worker test chưa kết thúc"
                );
            }

            repository.deleteById(offeringId);
        }
    }
}
```

Những điểm quan trọng:

- Không dùng một transaction test bao toàn bộ.
- TransactionTemplate được thực hiện trong từng worker thread.
- Điểm chờ nằm trước lúc UPDATE, không giữ lock rồi chờ worker kia cùng qua một barrier.
- Mỗi Future chỉ hoàn tất thành công sau khi TransactionTemplate hoàn tất transaction.
- Đọc lại bằng lời gọi repository mới sau khi hai worker đã kết thúc.
- Không chia sẻ EntityManager hoặc entity managed giữa hai thread.
- Datasource cần đủ connection và phải là môi trường test độc lập.

Test trên tập trung vào hàng cuối cùng dưới Read Committed và schema không có trigger làm đổi ngữ nghĩa. Với database/isolation khác, hãy xác định lại kết quả cạnh tranh, exception có thể xảy ra và chính sách retry.

## 15. Những phép thử bổ sung cần có

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| Quantity bằng 0 hoặc âm | Input bị từ chối; dữ liệu không đổi |
| Yêu cầu đúng số chỗ còn lại | Một dòng; số chỗ còn 0 |
| Yêu cầu vượt số chỗ | Không dòng; số chỗ không đổi |
| ID không tồn tại | Không dòng; không tạo dữ liệu mới |
| Offering đã đóng | Không dòng |
| Lỗi sau khi UPDATE thành công | Toàn transaction rollback |
| Entity cũ đã tải trước bulk update | Không sử dụng nó như trạng thái mới |
| Ghi qua JPA bằng version cũ | Phát hiện xung đột theo thiết kế version |
| Hai request cùng command key | Không tạo tác động hai lần nếu có hợp đồng idempotency |
| Nhiều hàng/counter liên quan | Các invariant tổng thể vẫn được giữ |

Không assert ID phải liên tục hoặc object Java tự đổi lại giá trị sau rollback. Hãy assert trạng thái bền vững và số command/đăng ký thực sự được chấp nhận.

Một lần chạy concurrency test thành công không phải chứng minh cho mọi lịch thực thi. Nó là bằng chứng triển khai cần kết hợp với hiểu biết về database, query và invariant.

## 16. So sánh với các lựa chọn kiểm soát đồng thời khác

| Cách tiếp cận | Phù hợp khi | Điều cần cân nhắc |
| --- | --- | --- |
| Conditional UPDATE | Quy tắc diễn đạt được trực tiếp trên hàng hiện tại | Row count, bulk state, idempotency |
| `@Version` và sửa entity | Cần thao tác domain trên entity và phát hiện bản cũ | Xung đột tại flush/commit, retry |
| Pessimistic lock | Cần giữ khóa trong quá trình quyết định nhiều bước | Chờ lock, deadlock, thời gian transaction |
| Isolation mạnh hơn | Cần kiểm soát anomaly rộng hơn một hàng | Chi phí và khả năng transaction bị hủy |

Conditional update không thay thế mọi loại khóa. Nó là một cách đưa một invariant phù hợp vào thao tác ghi để tránh khoảng trống giữa kiểm tra và thay đổi.

Nếu dùng nhiều cách trên cùng entity, cần bảo đảm các đường ghi tương thích, đặc biệt là version và các phép bulk update.

## 17. Quy trình thiết kế một cập nhật có điều kiện

1. Viết invariant cần giữ, ví dụ số chỗ không âm.
2. Xác định dữ liệu quyết định có nằm trên cùng một hàng không.
3. Đưa điều kiện chấp nhận vào WHERE.
4. Viết SET dựa trên giá trị database thay vì giá trị cũ tính ở Java.
5. Kiểm soát input và giới hạn số hàng mục tiêu.
6. Kiểm tra số dòng và phân biệt từ chối nghiệp vụ với lỗi thực thi.
7. Xác định transaction bao các bước ghi liên quan.
8. Xử lý persistence context, version, auditing và callback bị bỏ qua.
9. Kiểm tra constraint, index và kế hoạch thực thi.
10. Kiểm chứng cạnh tranh trên đúng database, rồi đánh giá retry/idempotency.

## 18. Bài thực hành

1. Tạo offering có sức chứa 10 và chạy các yêu cầu quantity hợp lệ, không hợp lệ và vượt chỗ.
2. Viết phiên bản đọc-trừ-save không có cơ chế bảo vệ phù hợp, giải thích lịch thực thi gây nhận quá số chỗ.
3. Dùng conditional update và kiểm tra số lượt thành công cùng số chỗ còn lại.
4. Thử hai transaction cạnh tranh cho chỗ cuối.
5. Tải entity trước bulk query rồi quan sát object cũ và entity được tải lại.
6. Thêm expectedVersion vào điều kiện và kiểm tra stale version trả 0 dòng.
7. Bổ sung bước tạo reservation trong cùng transaction, gây lỗi ở bước sau để xác minh số chỗ được phục hồi bởi rollback.
8. Thiết kế cách nhận biết một request được gửi lại sau timeout.

Kết quả cần đạt là khả năng diễn đạt một quy tắc nghiệp vụ bằng điều kiện cập nhật, dùng row count làm tín hiệu quyết định và xác định rõ những bảo đảm vẫn cần thiết ngoài một câu UPDATE.
