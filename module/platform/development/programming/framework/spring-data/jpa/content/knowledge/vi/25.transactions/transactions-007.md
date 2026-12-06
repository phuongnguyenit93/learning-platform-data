# Quy tắc rollback, checked exception và rollbackFor

Một phương thức có `@Transactional` ném exception không có nghĩa mọi thay đổi chắc chắn bị rollback. Spring cần quyết định exception đó có phù hợp với quy tắc rollback hay không, và transaction hiện tại có còn khả năng commit hay không.

Trong một tầng persistence dùng Spring Data JPA, sự khác biệt này rất dễ lộ ở các use case “đã thay đổi entity rồi mới phát hiện lỗi”. Một checked exception có thể đi tới người gọi trong khi dữ liệu vẫn được commit nếu quy tắc giao dịch không yêu cầu rollback.

Bài học giải thích mặc định, `rollbackFor`, `noRollbackFor`, lỗi bị bắt và trạng thái rollback-only. Ví dụ dùng Java 17, Spring Boot 3, Spring Data JPA và annotation `org.springframework.transaction.annotation.Transactional`.

## 1. Exception và kết quả transaction là hai thông tin khác nhau

Xét một use case:

```text
Bắt đầu transaction
    |
Tải khóa học
    |
Đổi tiêu đề
    |
Phát hiện lỗi và ném exception
    |
Spring áp dụng quy tắc giao dịch
    |
Commit hoặc rollback
```

Exception mô tả việc lời gọi Java không hoàn tất bình thường. Quy tắc rollback mô tả liệu những thay đổi trong transaction có phải bị hủy hay không.

Người gọi nhận được exception chưa đủ để kết luận database giữ nguyên. Ngược lại, method trả về bình thường cũng chưa đủ để kết luận commit thành công nếu transaction đã bị đánh dấu rollback-only.

Để phân tích đúng, cần biết:

- Exception nào thực sự đi qua transaction interceptor?
- Quy tắc nào áp dụng cho exception đó?
- Method đang mở transaction mới hay tham gia transaction ngoài?
- Có lỗi tài nguyên hoặc scope khác đã đánh dấu rollback-only không?

## 2. Quy tắc mặc định thông thường

Khi không có cấu hình tùy biến:

| Kết quả của method giao dịch | Quyết định mặc định ở ranh giới transaction |
| --- | --- |
| Trả về bình thường | Cố gắng commit nếu transaction vẫn hợp lệ |
| Ném `RuntimeException` hoặc subclass | Rollback |
| Ném `Error` | Rollback |
| Ném checked exception | Không mặc nhiên rollback |

Ví dụ checked exception gồm `IOException` và các exception tự định nghĩa kế thừa `Exception` nhưng không kế thừa `RuntimeException`.

`IllegalArgumentException`, `IllegalStateException` và các `DataAccessException` thường gặp trong Spring là unchecked exception. Chúng thuộc nhóm mặc định yêu cầu rollback khi thoát qua ranh giới giao dịch.

Các mặc định này có thể được thay đổi bằng rule của method hoặc chính sách toàn ứng dụng. Vì vậy, khi chẩn đoán một dự án có cấu hình riêng, không chỉ nhìn superclass của exception rồi dừng lại. [Tài liệu Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

Bảng trên cũng giả định đang xét một transaction có thể áp dụng quyết định đó. Nó không hứa “checked exception luôn commit”: database hoặc một scope khác có thể đã khiến transaction không còn commit được.

## 3. Checked exception trong Java không tự mang nghĩa rollback

Định nghĩa một lỗi nghiệp vụ:

```java
package com.example.learning;

public class CourseRejectedException extends Exception {

    public CourseRejectedException(String message) {
        super(message);
    }
}
```

Java yêu cầu người gọi catch hoặc khai báo `throws CourseRejectedException`. Yêu cầu kiểm tra ở mức ngôn ngữ này không phải cấu hình transaction của Spring.

Hai điều sau hoàn toàn khác nhau:

```java
public void rename(...) throws CourseRejectedException
```

và:

```java
@Transactional(rollbackFor = CourseRejectedException.class)
public void rename(...) throws CourseRejectedException
```

`throws` công bố một lỗi có thể phát sinh. `rollbackFor` công bố tác động giao dịch khi lỗi tương ứng đi qua transaction interceptor.

Không cần chuyển mọi checked exception thành RuntimeException chỉ để điều khiển rollback. Nếu checked exception là một phần thích hợp của hợp đồng ứng dụng, hãy cấu hình quy tắc giao dịch rõ ràng.

## 4. Mô hình đủ để quan sát dữ liệu sau lỗi

Entity dùng trong bài:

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
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private String title;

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
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException(
                "Tiêu đề không được rỗng"
            );
        }
        this.title = title;
    }
}
```

Repository:

```java
package com.example.learning;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long> {
}
```

Mỗi kiểu public được đặt trong tệp Java tương ứng. Ví dụ giả định ứng dụng có cấu hình Spring Boot/JPA, schema và database dành cho kiểm thử.

`@Version` phục vụ optimistic locking. Trong các phép thử phía dưới, không có cập nhật cạnh tranh; mục đích là tách ảnh hưởng của exception rule khỏi những lỗi khác.

## 5. So sánh checked exception với và không có rollbackFor

Service minh họa cố ý sửa dữ liệu rồi luôn báo lỗi:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseRollbackDemo {

    private final CourseRepository repository;

    public CourseRollbackDemo(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void renameWithDefaultRules(
            Long id,
            String newTitle)
            throws CourseRejectedException {

        renameAndFlush(id, newTitle);

        throw new CourseRejectedException(
            "Mô phỏng kiểm tra nghiệp vụ thất bại"
        );
    }

    @Transactional(
        rollbackFor = CourseRejectedException.class
    )
    public void renameWithRollbackFor(
            Long id,
            String newTitle)
            throws CourseRejectedException {

        renameAndFlush(id, newTitle);

        throw new CourseRejectedException(
            "Mô phỏng kiểm tra nghiệp vụ thất bại"
        );
    }

    @Transactional
    public void renameWithRuntimeFailure(
            Long id,
            String newTitle) {

        renameAndFlush(id, newTitle);

        throw new IllegalStateException(
            "Mô phỏng lỗi unchecked"
        );
    }

    private void renameAndFlush(
            Long id,
            String newTitle) {

        Course course = repository.findById(id)
            .orElseThrow();

        course.rename(newTitle);

        repository.flush();
    }
}
```

Đây là bean minh họa quy tắc, không phải một API sản phẩm cần luôn ném lỗi. Các kiểm tra có thể thực hiện trước khi ghi nên được thực hiện sớm; ví dụ cố ý đặt lỗi sau thay đổi để quan sát tác động của transaction.

`renameAndFlush` là helper private không có annotation transaction riêng. Nó chạy trong transaction đã được thiết lập khi gọi một trong ba public method qua Spring proxy.

### Dự đoán khi mỗi lời gọi mở transaction riêng

Giả sử tiêu đề ban đầu là `"Tiêu đề cũ"`, tiêu đề mới hợp lệ và không có lỗi database khác:

| Method | Exception tới người gọi | Tiêu đề đọc lại sau lời gọi |
| --- | --- | --- |
| `renameWithDefaultRules` | `CourseRejectedException` | Tiêu đề mới |
| `renameWithRollbackFor` | `CourseRejectedException` | Tiêu đề cũ |
| `renameWithRuntimeFailure` | `IllegalStateException` | Tiêu đề cũ |

Cùng một checked exception có thể dẫn đến kết quả database khác nhau vì metadata rollback khác nhau.

`flush` làm phép thử rõ hơn: UPDATE có cơ hội được gửi tới database trước khi exception phát sinh. Nó không commit transaction. Khi rollback, những thay đổi đó vẫn bị hủy theo cơ chế database.

Không có `save` trong helper vì entity được tải trong transaction đang managed; dirty checking và flush xử lý thay đổi. Việc này giúp tập trung vào ranh giới transaction thay vì nhầm lẫn “đã gọi save” với “đã commit”.

## 6. rollbackFor khớp theo kiểu và hệ kế thừa

Khai báo:

```java
@Transactional(
    rollbackFor = CourseRejectedException.class
)
```

áp dụng cho chính `CourseRejectedException` và các subclass của nó.

Có thể cấu hình nhiều loại:

```java
@Transactional(
    rollbackFor = {
        CourseRejectedException.class,
        java.io.IOException.class
    }
)
```

Hoặc chọn chính sách rộng:

```java
@Transactional(rollbackFor = Exception.class)
```

`Exception.class` bao gồm cả checked exception và RuntimeException. Nó không có nghĩa chỉ match checked exception. Với Error, mặc định rollback vẫn có ý nghĩa khi không bị một quy tắc khác thay đổi.

Lựa chọn rộng phù hợp khi hợp đồng của đơn vị công việc là “mọi exception thoát ra đều làm hủy thay đổi”. Tuy nhiên, hãy kiểm tra nhu cầu commit khi xuất hiện một lỗi được chấp nhận, thay vì áp dụng cùng một annotation cho mọi method.

Ưu tiên rule theo kiểu khi có thể. Kiểu được compiler kiểm tra và quan hệ kế thừa rõ ràng hơn một chuỗi tên.

## 7. noRollbackFor: một ngoại lệ đối với chính sách rollback

Có những trường hợp lỗi là một kết quả được chấp nhận và phần dữ liệu đã ghi vẫn cần được giữ lại. Có thể mô tả bằng `noRollbackFor`.

Ví dụ một checked exception đại diện cho cảnh báo không quan trọng:

```java
package com.example.learning;

public class NonCriticalWarning extends Exception {

    public NonCriticalWarning(String message) {
        super(message);
    }
}
```

Cấu hình:

```java
@Transactional(
    rollbackFor = Exception.class,
    noRollbackFor = NonCriticalWarning.class
)
public void updateAndReportWarning(...)
        throws NonCriticalWarning {
    // Thực hiện cập nhật được phép giữ lại.
    // Có thể ném NonCriticalWarning để thông báo.
}
```

Rule cụ thể hơn cho `NonCriticalWarning` thắng rule rộng `Exception`. Những exception khác khớp `Exception` vẫn yêu cầu rollback.

Bảng dự đoán, với cùng annotation trên:

| Exception thoát ra | Rule quyết định | Kết quả mong đợi nếu transaction còn hợp lệ |
| --- | --- | --- |
| `NonCriticalWarning` | `noRollbackFor` cụ thể | Có thể commit |
| Subclass của `NonCriticalWarning` | `noRollbackFor` theo hệ kế thừa | Có thể commit |
| Checked exception khác | `rollbackFor = Exception.class` | Rollback |
| RuntimeException khác | Rule rollback rộng | Rollback |

Không cấu hình hai rule mâu thuẫn cho cùng một kiểu rồi dựa vào thứ tự khai báo. Dùng một hệ thống quy tắc dễ giải thích.

`noRollbackFor` chỉ nói scope này không yêu cầu rollback vì exception đó. Nó không xóa rollback-only đã được đặt trước đó và không hồi phục một transaction bị database làm mất khả năng commit.

Đặc biệt, không dùng `noRollbackFor` cho mọi lỗi persistence chỉ để tiếp tục xử lý trên một transaction đã thất bại.

## 8. Cẩn thận với rollbackForClassName

Spring cũng cho phép:

```java
@Transactional(
    rollbackForClassName =
        "com.example.learning.CourseRejectedException"
)
```

Rule chuỗi khớp theo tên/pattern được hỗ trợ, không có cùng mức an toàn kiểu như `rollbackFor = CourseRejectedException.class`.

Một chuỗi quá rộng như `"Exception"` có thể khớp nhiều loại ngoài dự kiến. Những tên có hậu tố hoặc nested class cũng có thể trùng pattern chứa chuỗi.

Vì vậy, khi ứng dụng có thể tham chiếu trực tiếp tới class exception, chọn rule theo kiểu thường dễ kiểm tra và refactor hơn.

Các thuộc tính tương ứng là:

| Theo kiểu | Theo chuỗi |
| --- | --- |
| `rollbackFor` | `rollbackForClassName` |
| `noRollbackFor` | `noRollbackForClassName` |

Đừng hiểu chuỗi này như một biểu thức wildcard tùy ý. Hành vi khớp cần theo đúng API Spring của phiên bản đang sử dụng.

Một exception được bọc cũng cần được xem xét theo kiểu thực sự đi ra. Nếu chuyển checked exception thành một RuntimeException khác, đó là một exception khác đối với rule của ranh giới giao dịch; đừng mặc định rule cho checked exception bên trong luôn quyết định thay cho wrapper.

## 9. Catch bên trong method có thể làm rule không được áp dụng

Xét một method dạng:

```java
@Transactional(
    rollbackFor = CourseRejectedException.class
)
public boolean renameAndReport(
        Long id,
        String newTitle) {

    Course course = repository.findById(id)
        .orElseThrow();

    course.rename(newTitle);

    try {
        validateCourse(course);
        return true;
    } catch (CourseRejectedException ex) {
        return false;
    }
}
```

`validateCourse` ở đây là bước kiểm tra có thể ném checked exception. Giả sử nó chỉ ném lỗi nghiệp vụ Java và chưa đánh dấu rollback-only ở nơi khác.

Exception đã bị catch trước khi method trả về. Transaction interceptor thấy một lần trả về bình thường, không thấy `CourseRejectedException` thoát ra để áp dụng `rollbackFor`. Kết quả false không tự có nghĩa rollback.

Có ba hướng cần cân nhắc theo hợp đồng:

1. Để exception thoát qua ranh giới transaction, rồi chuyển nó thành response ở lớp gọi ngoài.
2. Đánh dấu rollback-only tường minh nếu method thực sự cần trả về kết quả thay cho ném lỗi.
3. Chuyển cấu trúc xử lý để việc quyết định thất bại diễn ra trước khi thay đổi dữ liệu khi có thể.

Việc controller catch exception **sau khi** gọi service qua proxy không làm transaction quay lại commit. Quyết định tại ranh giới service đã được áp dụng trước khi exception tới controller.

## 10. Khi cần đánh dấu rollback-only tường minh

Một cách có thể dùng trong service được Spring quản lý:

```java
@Transactional
public boolean renameAndReport(
        Long id,
        String newTitle) {

    Course course = repository.findById(id)
        .orElseThrow();

    course.rename(newTitle);

    try {
        validateCourse(course);
        return true;
    } catch (CourseRejectedException ex) {
        TransactionAspectSupport
            .currentTransactionStatus()
            .setRollbackOnly();

        return false;
    }
}
```

Import:

```java
import org.springframework.transaction.interceptor
    .TransactionAspectSupport;
```

Đoạn này đòi hỏi đang có transaction status phù hợp với transaction advice. Nó làm code phụ thuộc trực tiếp vào hạ tầng Spring, nên cần dùng có chủ đích.

Nếu hợp đồng có thể dùng exception và annotation declarative rõ ràng, cách đó thường dễ đọc hơn. Không dùng rollback-only như một cơ chế điều khiển luồng ngầm khiến người gọi nhận “thành công” dù dữ liệu bị hủy.

Nếu method chỉ tham gia transaction ngoài, việc đánh dấu rollback-only còn ảnh hưởng tới khả năng commit của toàn đơn vị công việc bên ngoài.

## 11. Catch lỗi từ một bean giao dịch khác có thể dẫn tới UnexpectedRollbackException

Đây là trường hợp khác với catch một lỗi Java nội bộ ở phần 9.

Một facade gọi bean `CourseRollbackDemo`:

```java
package com.example.learning;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseRollbackFacade {

    private final CourseRollbackDemo demo;

    public CourseRollbackFacade(CourseRollbackDemo demo) {
        this.demo = demo;
    }

    @Transactional
    public boolean tryRename(
            Long id,
            String title) {

        try {
            demo.renameWithRollbackFor(id, title);
            return true;
        } catch (CourseRejectedException ex) {
            return false;
        }
    }
}
```

Với propagation `REQUIRED` thông thường:

```text
Facade mở transaction
    |
Gọi demo qua proxy
    |
demo tham gia cùng transaction
    |
Checked exception thoát khỏi demo
    |
rollbackFor của demo đánh dấu transaction rollback-only
    |
Facade catch và trả false
    |
Facade cố hoàn tất transaction
    |
Rollback; có thể nhận UnexpectedRollbackException
```

Catch ở facade không gỡ được dấu rollback-only mà scope bên trong đã đặt. Người gọi facade có thể không nhận được false vì exception xuất hiện khi transaction ngoài hoàn tất.

Spring sử dụng `UnexpectedRollbackException` để người gọi không hiểu nhầm một quá trình đã bị rollback thành commit thành công. [Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

Muốn cho một bước có thể thất bại độc lập mà bước ngoài vẫn commit, phải thiết kế ranh giới giao dịch phù hợp với nghiệp vụ. `REQUIRES_NEW` tạo một transaction độc lập khi được áp dụng đúng, nhưng cũng cho phép commit độc lập và có chi phí tài nguyên riêng. Nó không phải cách sửa chung cho mọi UnexpectedRollbackException.

## 12. Quy tắc rollback cần một ranh giới transaction thực sự

Annotation chỉ có tác dụng nếu hạ tầng giao dịch đang áp dụng nó.

Trong proxy mode thông thường:

- Service cần là Spring bean.
- Lời gọi cần đi qua proxy.
- Tự gọi method có annotation từ cùng object không tự kích hoạt advice của method được gọi.
- Tự `new` service trong test không nhận transaction interceptor.
- Thread mới không tự thừa hưởng transaction gắn với thread của lời gọi.

Trong `CourseRollbackDemo`, ba public method phải được gọi qua bean Spring. Helper private `renameAndFlush` không cần annotation riêng vì transaction đã có ở public entry point.

Nếu gọi một method không được bao transaction và từng repository call tự chạy transaction riêng, thêm `rollbackFor` vào một method không được proxy áp dụng sẽ không hủy được những transaction đã commit trước đó.

## 13. Chính sách toàn cục có thể thay đổi mặc định checked exception

Từ Spring Framework 6.2, có thể cấu hình chính sách mặc định rollback cho mọi exception:

```java
@Configuration(proxyBeanMethods = false)
@EnableTransactionManagement(
    rollbackOn = RollbackOn.ALL_EXCEPTIONS
)
public class TransactionConfig {
}
```

Các import:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation
    .EnableTransactionManagement;
import org.springframework.transaction.annotation.RollbackOn;
```

Đây là một lựa chọn cấu hình riêng, **không được bật trong các ví dụ đối chiếu mặc định của bài này**. Nếu ứng dụng đã chọn chính sách này, trường hợp checked exception ở `renameWithDefaultRules` sẽ có kết quả khác với bảng ở phần 5.

Rule cụ thể của transaction vẫn cần được xem xét khi có cấu hình toàn cục. Hãy ghi rõ chính sách của dự án và kiểm chứng các ngoại lệ cần commit, thay vì chỉ đổi cấu hình mà không đánh giá hợp đồng. [Using @Transactional: cấu hình rollback từ Spring Framework 6.2](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

## 14. Rollback không hoàn tác mọi thứ nhìn thấy trong chương trình

Rollback database không tự làm những việc sau:

| Trạng thái hoặc tác động | Điều cần hiểu |
| --- | --- |
| Field của object Java đã đổi | Object có thể vẫn giữ giá trị mới trong bộ nhớ |
| Entity/persistence context sau lỗi | Không nên tái sử dụng như bằng chứng trạng thái database |
| Email hoặc HTTP request đã gửi | Transaction JPA không tự thu hồi tác động đó |
| File đã ghi | Không tự được xóa hoặc hoàn tác |
| Transaction khác đã commit | Không bị rollback theo chỉ vì transaction hiện tại thất bại |
| Giá trị sequence/ID đã cấp | Không nên kỳ vọng được dùng lại liên tục |

Khi cần xác nhận kết quả, đọc lại database từ một transaction/persistence context mới.

Nếu use case cần ghi dữ liệu và phát thông báo với bảo đảm nhất quán, thiết kế chính sách sau commit, outbox hoặc cơ chế phù hợp. Chỉ thêm `rollbackFor` không làm các hệ thống bên ngoài tham gia giao dịch JPA.

## 15. Kiểm chứng bằng test không có transaction bao ngoài

Một `@DataJpaTest` mặc định thường có transaction do test framework quản lý. Transaction đó có thể che đi sự khác biệt giữa method tự mở giao dịch và method chỉ tham gia giao dịch.

Ví dụ dưới đây tắt transaction test, gọi service thật và đọc lại dữ liệu sau khi method đã kết thúc:

```java
package com.example.learning;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
@Import(CourseRollbackDemo.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class CourseRollbackRuleTest {

    @Autowired
    CourseRepository repository;

    @Autowired
    CourseRollbackDemo demo;

    Long courseId;

    @BeforeEach
    void setUp() {
        courseId = repository
            .save(new Course("Tiêu đề cũ"))
            .getId();
    }

    @AfterEach
    void cleanUp() {
        if (courseId != null) {
            repository.deleteById(courseId);
        }
    }

    @Test
    void checkedExceptionCommitsUnderStandardDefaults() {
        assertThatThrownBy(() ->
            demo.renameWithDefaultRules(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(CourseRejectedException.class);

        assertTitle("Tiêu đề mới");
    }

    @Test
    void rollbackForRollsBackCheckedException() {
        assertThatThrownBy(() ->
            demo.renameWithRollbackFor(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(CourseRejectedException.class);

        assertTitle("Tiêu đề cũ");
    }

    @Test
    void runtimeExceptionRollsBackByDefault() {
        assertThatThrownBy(() ->
            demo.renameWithRuntimeFailure(
                courseId,
                "Tiêu đề mới"
            )
        ).isInstanceOf(IllegalStateException.class);

        assertTitle("Tiêu đề cũ");
    }

    private void assertTitle(String expected) {
        Course reloaded = repository.findById(courseId)
            .orElseThrow();

        assertThat(reloaded.getTitle())
            .isEqualTo(expected);
    }
}
```

Điều kiện để phép thử có ý nghĩa:

- Không bật chính sách rollback toàn cục cho checked exception.
- Service được import thành bean, không được tạo thủ công bằng `new`.
- Dùng database test và entity/repository trong phạm vi scan phù hợp.
- Các lời gọi không tham gia một transaction khác bên ngoài.
- Không có lỗi constraint hoặc lỗi tài nguyên khiến transaction bị đánh dấu rollback-only ngoài dự kiến.

Fixture được tạo và xóa qua các thao tác CRUD có transaction riêng. Sau method service, `findById` đọc trong phạm vi của lời gọi repository mới, thay vì chỉ kiểm tra object đã đổi trong service.

Không đặt `rollbackFor` lên test method rồi cho rằng đã kiểm thử rule của ứng dụng: transaction do Spring Test quản lý có các thuộc tính hỗ trợ khác với transaction ứng dụng. Tài liệu test còn lưu ý việc flush để tránh các phép thử ORM thành công trước khi lỗi thực sự được đẩy tới database. [Transaction Management trong Spring Test](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html).

## 16. Đọc triệu chứng theo nguyên nhân

| Triệu chứng | Khả năng cần kiểm tra |
| --- | --- |
| Có exception nhưng dữ liệu vẫn đổi | Checked exception chưa có rule rollback hoặc lời gọi không được bao transaction đúng |
| Đã có rollbackFor nhưng dữ liệu vẫn đổi | Exception bị catch, sai kiểu thực tế, self-invocation hoặc các bước đã commit riêng |
| Catch lỗi rồi vẫn nhận UnexpectedRollbackException | Scope bên trong hoặc tài nguyên đã đánh dấu rollback-only |
| noRollbackFor không làm transaction commit | Rule này không gỡ được trạng thái không thể commit |
| Log có UPDATE nhưng dữ liệu không đổi sau lỗi | Flush đã xảy ra nhưng transaction bị rollback |
| Object vẫn có tiêu đề mới sau rollback | Đó là trạng thái bộ nhớ, cần đọc lại database |
| Test mọi trường hợp đều “giữ nguyên” | Transaction test có thể đang rollback cả quá trình |
| Thay exception superclass làm kết quả đổi | Hợp đồng lỗi đã tác động đến rule mặc định |

Khi chẩn đoán, tìm exception đi qua từng proxy thay vì chỉ đọc exception được controller trả ra. Một lớp có thể wrap hoặc catch lỗi trước khi nó tới ranh giới tiếp theo.

## 17. Thiết kế chính sách rollback theo use case

Một quy trình thực tế:

1. Xác định những thay đổi phải cùng được giữ hoặc cùng bị hủy.
2. Đặt transaction ở entry point đủ bao những thay đổi đó.
3. Liệt kê các checked exception và unchecked exception có thể thoát ra.
4. Ghi rõ loại nào có nghĩa “toàn bộ hành động thất bại”.
5. Dùng rule theo kiểu, với phạm vi rộng/hẹp có chủ đích.
6. Xem lại các catch và wrapper, đặc biệt khi chuyển exception thành boolean hoặc DTO.
7. Kiểm tra các bean giao dịch được gọi bên trong và khả năng rollback-only.
8. Viết test assert dữ liệu sau lời gọi, không chỉ assert exception.
9. Kiểm tra riêng tác động ngoài database và các transaction độc lập.

Quyết định một exception là checked hay unchecked nên phản ánh hợp đồng lỗi của ứng dụng. Quyết định rollback nên phản ánh tính nguyên tử của đơn vị công việc. Hai quyết định có liên hệ qua mặc định Spring, nhưng không nên bị trộn thành một lựa chọn ngầm.

## 18. Bài thực hành

1. Chạy ba trường hợp trong `CourseRollbackRuleTest` và giải thích dữ liệu đọc lại.
2. Tạo subclass của `CourseRejectedException`, xác minh rule theo kiểu vẫn áp dụng.
3. Thêm `rollbackFor = Exception.class` cùng `noRollbackFor` cụ thể và kiểm tra cả hai nhánh.
4. Catch checked exception ngay bên trong service rồi trả false; dự đoán trước kết quả database.
5. Gọi service rollbackFor từ một facade REQUIRED có catch lỗi; quan sát lỗi tại lúc transaction ngoài kết thúc.
6. Đọc lại entity sau rollback bằng context mới và so với object đã sửa trước đó.
7. Nếu dự án dùng Spring Framework 6.2 trở lên, thử cấu hình rollback toàn cục trong một biến thể riêng và cập nhật ma trận dự đoán.

Kết quả cần đạt là khả năng giải thích vì sao một exception dẫn đến commit, rollback hoặc rollback-only, đồng thời chứng minh điều đó bằng trạng thái dữ liệu sau khi ranh giới giao dịch hoàn tất.
