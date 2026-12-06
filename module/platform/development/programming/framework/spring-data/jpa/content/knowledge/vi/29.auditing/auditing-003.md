# @CreatedBy, @LastModifiedBy và AuditorAware

Một bản ghi có thời điểm tạo và sửa vẫn chưa trả lời được ai thực hiện thay đổi. Trong ứng dụng học trực tuyến, người tạo một ghi chú có thể là học viên, người sửa sau đó có thể là biên tập viên, còn một đợt chuẩn hóa dữ liệu có thể do tác vụ nền thực hiện. Spring Data JPA cung cấp `@CreatedBy`, `@LastModifiedBy` và `AuditorAware` để gắn danh tính người hoặc tiến trình đang thao tác vào entity.

Bài học thuộc chương **Auditing** của Spring Data JPA. Mục tiêu là xây dựng cơ chế ghi nhận người thao tác có nguồn danh tính đáng tin cậy, phù hợp với vòng đời entity, ranh giới giao dịch và cách kiểm thử của tầng persistence. Ví dụ dùng Java 17, Spring Boot 3.x, Spring Data JPA 3.x, Spring Security 6.x và các import `jakarta.persistence`.

## 1. Mỗi thành phần trả lời một câu hỏi

| Thành phần | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| `@CreatedBy` | Ai được ghi nhận là người tạo entity? | `usr:1042` |
| `@LastModifiedBy` | Ai được ghi nhận ở lần cập nhật gần nhất? | `usr:2087` |
| `AuditorAware<T>` | Trong ngữ cảnh thực thi hiện tại, danh tính dùng để gán là gì? | Đọc mã người dùng từ principal đã xác thực |
| `@CreatedDate` | Entity được tạo vào thời điểm nào? | Một giá trị `Instant` |
| `@LastModifiedDate` | Entity được cập nhật gần nhất vào thời điểm nào? | Một giá trị `Instant` |

Hai annotation đầu là metadata trên entity. Chúng không tự đăng nhập người dùng, không tự biết principal của ứng dụng và không tự lấy thông tin từ một HTTP header. `AuditorAware<T>` là điểm nối giữa hạ tầng auditing và nguồn danh tính do ứng dụng chọn. Kiểu `T` phải tương thích với kiểu thuộc tính được đánh dấu `@CreatedBy` và `@LastModifiedBy`. [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/3.5/auditing.html)

Ví dụ, `AuditorAware<String>` phù hợp với hai thuộc tính `String`. Nếu dùng thuộc tính kiểu `Long`, nên cung cấp `AuditorAware<Long>` theo cùng mô hình định danh. Không khai báo một bên là ID, bên kia là đối tượng người dùng rồi trông chờ framework tự hiểu cách chuyển đổi.

### 1.1. Người thao tác khác với chủ sở hữu nghiệp vụ

Trong một phiếu hỗ trợ, `createdBy` có thể là nhân viên tạo phiếu thay khách hàng. Người khách hàng mà phiếu thuộc về phải nằm ở thuộc tính nghiệp vụ riêng, chẳng hạn `customerId`.

Tương tự, một biên tập viên có thể sửa ghi chú của học viên. `lastModifiedBy` ghi nhận biên tập viên đang thực hiện thao tác; `ownerId` vẫn có thể là học viên. Không dùng một cột cho cả hai ý nghĩa vì các quy tắc chuyển quyền sở hữu và ghi nhận người thao tác khác nhau.

### 1.2. Hai cột không phải toàn bộ lịch sử thay đổi

Giả sử Alice tạo ghi chú, Bob sửa tiêu đề rồi Carol sửa nội dung. Sau cùng, hai cột có thể là:

```text
created_by       = usr:alice
last_modified_by = usr:carol
```

Chỉ nhìn chúng không biết Bob đã sửa gì, sửa lúc nào hoặc có bao nhiêu lần thay đổi. Khi cần lịch sử phiên bản, giá trị trước và sau, lý do thay đổi hoặc sự kiện xóa, phải thiết kế cơ chế bổ sung như bảng lịch sử, Hibernate Envers hoặc sự kiện nghiệp vụ được lưu bền vững. Không có annotation `@DeletedBy` tương đương trong bộ annotation đang xét.

## 2. Chọn định danh trước khi viết `AuditorAware`

Bài này dùng chuỗi định danh ổn định:

```text
usr:1042
usr:2087
svc:course-importer
```

Đây là quy ước minh họa của ứng dụng, không phải định dạng bắt buộc của Spring. Mã định danh nên tồn tại độc lập với tên hiển thị hoặc địa chỉ email vì các thông tin đó có thể thay đổi.

| Cách lưu | Ưu điểm | Điều cần quyết định |
| --- | --- | --- |
| ID dạng `String`, `Long`, `UUID` | Gọn, ít phụ thuộc việc tải entity người dùng | Cách giải thích ID khi tài khoản đã đổi tên hoặc bị xóa |
| Quan hệ tới entity người dùng | Có thể điều hướng tới dữ liệu người dùng | Khóa ngoại, lazy loading, vòng đời tài khoản và tác động tới truy vấn |
| Tên hoặc email tại thời điểm thay đổi | Thuận tiện khi đọc trực tiếp | Tính ổn định, thông tin cá nhân và ý nghĩa khi tài khoản thay đổi |

Với nền tảng có nhiều nguồn đăng nhập, ID `42` từ hai nhà cung cấp danh tính có thể trùng nhau. Với hệ thống nhiều tenant, ID cục bộ của hai tenant cũng có thể giống nhau. Chọn một định danh toàn cục của ứng dụng hoặc lưu đủ thành phần để phân biệt nguồn và phạm vi. Không nối chuỗi tùy tiện nếu dữ liệu cần được truy vấn, kiểm tra hoặc bảo toàn quan hệ theo từng thành phần.

Không lưu access token, mật khẩu hoặc toàn bộ đối tượng authentication vào cột audit. Cột audit chỉ cần định danh đủ để giải thích người thực hiện theo mô hình dữ liệu của ứng dụng.

## 3. Auditing diễn ra ở vòng đời persistence

Luồng điển hình là:

```mermaid
sequenceDiagram
    participant S as Service trong transaction
    participant E as EntityManager
    participant L as AuditingEntityListener
    participant A as AuditorAware
    participant C as Ngữ cảnh danh tính
    participant D as Cơ sở dữ liệu
    S->>E: Persist entity hoặc thay đổi entity đang quản lý
    E->>L: Callback tạo hoặc cập nhật
    L->>A: getCurrentAuditor()
    A->>C: Đọc danh tính của lần thực thi hiện tại
    C-->>A: Mã người hoặc tác vụ
    A-->>L: Optional chứa định danh
    L->>E: Gán thuộc tính audit
    E->>D: INSERT hoặc UPDATE khi đồng bộ dữ liệu
```

Callback tạo và cập nhật không phải interceptor chạy cho mọi HTTP request. Khi entity được persist, callback tạo có thể chạy trước thời điểm commit; callback cập nhật thường gắn với quá trình flush khi có cập nhật entity. Cần giữ đúng ngữ cảnh người thao tác cho đến khi các callback liên quan hoàn tất.

Ba hệ quả quan trọng:

- Đọc entity không làm nó tự có người sửa mới.
- Gọi setter nhiều lần không có nghĩa là sinh bấy nhiêu bản ghi lịch sử audit.
- Entity trong bộ nhớ đã có `createdBy` hoặc `lastModifiedBy` không chứng minh transaction đã commit; transaction vẫn có thể rollback.

Đừng đổi danh tính giữa các bước của một đơn vị công việc chỉ để điều khiển cột audit. Nếu một nghiệp vụ thực sự cần phân biệt người khởi tạo và tiến trình thực thi, hãy biểu diễn hai vai trò đó rõ ràng thay vì phụ thuộc thời điểm flush.

## 4. Ví dụ hoàn chỉnh: ghi nhận người tạo và sửa ghi chú

Ví dụ chọn chính sách sau:

1. Hai trường audit lưu `String` là định danh ổn định.
2. Những lần ghi entity qua đường thực thi này phải có người dùng đã xác thực.
3. Thiếu hoặc không hiểu principal thì từ chối ghi, thay vì tự gán `SYSTEM`.
4. Lúc tạo, cả người tạo và người sửa gần nhất đều được gán cùng danh tính.

Chính sách này phù hợp với luồng web ghi dữ liệu của người dùng. Phần sau sẽ xét tác vụ nền. Mỗi lớp public bên dưới đặt trong file Java tương ứng; các lớp nằm trong package được ứng dụng quét.

### 4.1. Principal chỉ mang định danh cần thiết

```java
import java.security.Principal;
import java.util.Objects;

public record ApplicationPrincipal(String subjectId) implements Principal {
    public ApplicationPrincipal {
        Objects.requireNonNull(subjectId, "subjectId");
        if (subjectId.isBlank() || subjectId.length() > 100) {
            throw new IllegalArgumentException("Invalid audit subject ID");
        }
    }

    @Override
    public String getName() {
        return subjectId;
    }
}
```

Đây là principal do tầng authentication của ứng dụng tạo sau khi xác thực thành công. Nó không phải entity JPA và không giữ persistence context. Nếu ứng dụng đang dùng `UserDetails` tùy biến hoặc `Jwt`, hãy ánh xạ từ kiểu principal thực tế sang định danh ổn định tương ứng.

Chỉ định nghĩa record này chưa làm Spring Security tự chuyển principal hiện tại thành kiểu đó. Cần tích hợp nó ở nơi tạo `Authentication`, chẳng hạn authentication provider hoặc converter phù hợp. Trong ví dụ, việc tích hợp xác thực được coi là hợp đồng đã có của ứng dụng; ta không xây dựng lại luồng đăng nhập.

### 4.2. Exception thể hiện chính sách thiếu danh tính

```java
public class MissingAuditActorException extends IllegalStateException {
    public MissingAuditActorException(String message) {
        super(message);
    }
}
```

Exception này làm lỗi cấu hình hoặc thiếu ngữ cảnh xuất hiện rõ ràng. Khi nó phát sinh trong transaction ghi thông thường, luồng gọi phải coi thao tác persistence là thất bại và xử lý theo ranh giới giao dịch của ứng dụng.

### 4.3. `AuditorAware` đọc Spring Security

```java
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AuthenticationTrustResolver;
import org.springframework.security.authentication.AuthenticationTrustResolverImpl;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.Optional;

public class SecurityAuditorAware implements AuditorAware<String> {
    private final AuthenticationTrustResolver trustResolver =
        new AuthenticationTrustResolverImpl();

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
                || !authentication.isAuthenticated()
                || trustResolver.isAnonymous(authentication)) {
            throw new MissingAuditActorException(
                "An authenticated actor is required for audited writes"
            );
        }

        if (!(authentication.getPrincipal()
                instanceof ApplicationPrincipal principal)) {
            throw new MissingAuditActorException(
                "Unsupported principal type for auditing"
            );
        }

        return Optional.of(principal.subjectId());
    }
}
```

Kiểm tra anonymous có chủ ý. Spring Security có thể đặt `AnonymousAuthenticationToken` vào security context; chỉ xét `isAuthenticated()` không đủ để kết luận đây là người dùng đã đăng nhập theo nghĩa nghiệp vụ. `AuthenticationTrustResolver` cung cấp cách nhận biết loại authentication này. [Spring Security: Anonymous Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/anonymous.html)

Đoạn mã cũng không ép kiểu principal mà không kiểm tra. Điều này giúp phát hiện khi authentication trong môi trường thực tế đang cung cấp `UserDetails`, `Jwt` hoặc `String` khác hợp đồng. Không lấy `principal.toString()` làm ID để che sự không khớp kiểu.

Nếu ứng dụng chấp nhận hoặc không chấp nhận authentication dạng remember-me cho thao tác nào đó, quy tắc này cần được quyết định ở tầng bảo mật. Auditing ghi nhận người thực hiện; nó không thay thế kiểm tra quyền của người đó đối với ghi chú đang sửa.

### 4.4. Đăng ký đúng bean và bật JPA auditing

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration(proxyBeanMethods = false)
@EnableJpaAuditing(
    auditorAwareRef = "currentAuditor",
    modifyOnCreate = true
)
public class JpaAuditConfiguration {
    @Bean
    public AuditorAware<String> currentAuditor() {
        return new SecurityAuditorAware();
    }
}
```

`auditorAwareRef` là **tên bean**, không phải tên class. Khai báo tường minh giúp hạ tầng chọn đúng bean khi ứng dụng có nhiều cách xác định actor. Chỉ có một bean `AuditorAware` cũng chưa thay thế bước bật JPA auditing và đăng ký entity listener.

`modifyOnCreate = true` có nghĩa lần tạo cũng được đánh dấu là lần sửa. Đây cũng là giá trị mặc định của annotation, nhưng ví dụ ghi rõ để hợp đồng với schema dễ đọc. Nếu đặt `false`, cần xem lại kỳ vọng về `lastModifiedBy`, `lastModifiedAt` và khả năng để trống của các cột lúc insert. [EnableJpaAuditing API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaAuditing.html)

Dự án cần hạ tầng Spring Data JPA và các dependency auditing phù hợp, bao gồm `spring-aspects` theo hướng dẫn của Spring Data JPA. Khi dùng dependency management của Spring Boot, giữ các thư viện Spring đồng bộ theo bộ phiên bản của Boot; tránh tự trộn các phiên bản rời rạc. Ví dụ này đăng ký listener theo từng entity bằng annotation ở bước tiếp theo.

### 4.5. Entity với các thuộc tính audit

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "learning_note")
@EntityListeners(AuditingEntityListener.class)
public class LearningNote {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @CreatedBy
    @Column(name = "created_by", nullable = false,
            updatable = false, length = 100)
    private String createdBy;

    @LastModifiedBy
    @Column(name = "last_modified_by", nullable = false, length = 100)
    private String lastModifiedBy;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "last_modified_at", nullable = false)
    private Instant lastModifiedAt;

    @Version
    private Long version;

    protected LearningNote() {
    }

    public LearningNote(String title) {
        rename(title);
    }

    public void rename(String title) {
        Objects.requireNonNull(title, "title");
        String normalized = title.strip();
        if (normalized.isEmpty() || normalized.length() > 200) {
            throw new IllegalArgumentException("Invalid title");
        }
        this.title = normalized;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getLastModifiedAt() {
        return lastModifiedAt;
    }

    public Long getVersion() {
        return version;
    }
}
```

`@CreatedBy` và `@LastModifiedBy` được import từ `org.springframework.data.annotation`, còn `@EntityListeners` là annotation JPA. Nhầm package hoặc chỉ thêm cột mà thiếu listener đều có thể làm cơ chế không hoạt động như mong đợi.

`updatable = false` ngăn thuộc tính người tạo và thời điểm tạo tham gia các câu SQL update do mapping này sinh ra. Nó không phải một cơ chế bảo mật toàn hệ thống: native SQL, tài khoản có quyền ghi trực tiếp hoặc đường cập nhật khác vẫn phải được kiểm soát. Không cung cấp setter tùy ý cho các trường audit cũng giúp API của domain rõ hơn.

Nếu nhiều entity dùng cùng bộ thuộc tính, có thể đưa chúng vào `@MappedSuperclass` và cấu hình listener phù hợp ở lớp nền. Vẫn phải giữ kiểu actor, tên cột và tính nullable thống nhất với schema; không cần lặp lại annotation ở mọi lớp chỉ để tạo cảm giác đầy đủ.

### 4.6. Repository và service không nhận actor từ request

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface LearningNoteRepository
        extends JpaRepository<LearningNote, Long> {
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LearningNoteService {
    private final LearningNoteRepository notes;

    public LearningNoteService(LearningNoteRepository notes) {
        this.notes = notes;
    }

    @Transactional
    public Long create(String title) {
        return notes.save(new LearningNote(title)).getId();
    }

    @Transactional
    public void rename(Long noteId, String title) {
        LearningNote note = notes.findById(noteId).orElseThrow();
        note.rename(title);
    }
}
```

Khi sửa một entity đang được quản lý, dirty checking và quá trình flush sẽ xử lý thay đổi. Không cần gọi `save()` thêm chỉ để ép `@LastModifiedBy` hoạt động.

DTO của API chỉ nên chứa dữ liệu mà người gọi được phép thay đổi, chẳng hạn `title`. Không ánh xạ `createdBy` hoặc `lastModifiedBy` do client gửi vào entity rồi tin rằng chúng là bằng chứng người thực hiện. Tránh nhận toàn bộ entity detached từ request và `merge` không kiểm soát: dữ liệu audit có thể bị chép theo cùng các thuộc tính khác.

## 5. `Optional.empty()` là một chính sách có hậu quả

Chữ ký SPI là:

```java
Optional<T> getCurrentAuditor();
```

`Optional.empty()` biểu diễn việc không cung cấp được actor trong lần gọi đó; nó không có nghĩa là một danh tính mặc định có tên `SYSTEM`. Không trả `null` thay cho `Optional.empty()`. [AuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AuditorAware.html)

Ba lựa chọn thường gặp:

| Chính sách | Khi nào hợp lý? | Điều phải bảo đảm |
| --- | --- | --- |
| Từ chối khi thiếu actor | Các thao tác bắt buộc truy nguyên người thực hiện | Lỗi được phát hiện rõ và giao dịch không được báo thành công |
| Trả `Optional.empty()` | Ứng dụng chấp nhận một số thay đổi không có actor | Schema và cách giải thích dữ liệu thiếu phải rõ ràng |
| Cung cấp actor của tác vụ hệ thống | Tác vụ nền có danh tính thực thi đã xác định | Actor được đặt ở ranh giới thực thi đáng tin cậy |

Khi không cung cấp actor, không nên trông chờ framework tự suy luận một người khác. Đặc biệt, trên bản ghi cũ, một giá trị `lastModifiedBy` còn tồn tại không chứng minh lần sửa hiện tại đã xác định được người thực hiện. Đó là lý do cần kiểm tra cả đường thiếu danh tính, thay vì chỉ kiểm tra dữ liệu sau các lần ghi thành công.

Bài này chọn từ chối ngay trong resolver. Các cột `nullable = false` là hàng rào dữ liệu bổ sung, không phải sự thay thế cho thông báo lỗi nghiệp vụ. Nếu để auditing không gán gì rồi chờ lỗi constraint khi flush, lỗi có thể khó giải thích hơn và xuất hiện muộn hơn.

## 6. Tác vụ nền, bất đồng bộ và thông điệp

### 6.1. Không có người dùng HTTP là trường hợp bình thường

Một tác vụ đồng bộ danh mục hoặc hết hạn dữ liệu có thể không chạy trong security context của người dùng. Với resolver ở ví dụ, tác vụ đó sẽ bị từ chối ghi entity được audit. Đây là hệ quả của chính sách đã chọn, không phải lý do để bỏ auditing.

Có thể tổ chức nguồn actor theo ngữ cảnh:

| Luồng thực thi | Nguồn actor phù hợp |
| --- | --- |
| Request của người dùng | Principal đã xác thực của request |
| Scheduler thuần hệ thống | ID của tác vụ được cấu hình và kiểm soát, như `svc:course-sync` |
| Nhập dữ liệu do người dùng khởi tạo | Người khởi tạo và/hoặc actor thực thi theo mô hình đã công bố |
| Consumer của message | Danh tính đã xác minh từ hợp đồng message và danh tính của consumer |
| Migration dữ liệu | Actor của đợt migration, phân biệt với người tạo lịch sử thật |

Nếu một tiến trình chỉ chạy job, một `AuditorAware` dành riêng cho tiến trình đó có thể trả actor dịch vụ cố định. Với ứng dụng vừa phục vụ web vừa chạy job, nên có ngữ cảnh thực thi được đặt rõ ràng tại ranh giới job và một resolver kết hợp theo quy tắc đã định. Không dùng chuỗi `SYSTEM` làm fallback cho mọi lỗi authentication vì nó sẽ che những request bị mất danh tính.

Nếu dùng `ThreadLocal` để giữ actor của tác vụ, phải dọn hoặc khôi phục giá trị trong `finally`, hỗ trợ phạm vi lồng nhau và không để dữ liệu của job trước rò sang job sau trong thread pool. Cơ chế audit không được cho phép người gọi tự đặt actor tùy ý qua header chưa xác minh.

### 6.2. `@Async` không tự mang theo mọi ngữ cảnh

Trong môi trường servlet thông thường, security context thường gắn với từng thread. Công việc chuyển sang thread khác có thể mất context. Spring Security có các lớp như `DelegatingSecurityContextRunnable` và `DelegatingSecurityContextAsyncTaskExecutor` để hỗ trợ truyền và dọn security context đúng phạm vi. [Spring Security: Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)

Trước khi dùng cơ chế truyền context, hãy quyết định actor của công việc là người gửi yêu cầu hay tiến trình thực thi. Một job chạy lại nhiều giờ sau thường cần danh tính và quyền thực thi được xác định lại theo hợp đồng của job; không nên lưu toàn bộ security context hoặc token vào payload để giữ chúng vô thời hạn.

Transaction của luồng gửi yêu cầu cũng không tự trở thành transaction của worker bất đồng bộ. Worker cần ranh giới giao dịch phù hợp và actor phải hiện diện trong khoảng thời gian JPA thực hiện các callback audit.

### 6.3. JPA vẫn là mô hình đồng bộ trong ví dụ

`ReactiveAuditorAware` có mục đích cho hạ tầng reactive phù hợp; không thay interface của JPA đồng bộ bằng interface reactive rồi mong JPA tự đọc Reactor context. Nếu dùng Reactor quanh công việc JPA, cần một thiết kế rõ ràng cho thread, transaction và cách đưa danh tính sang ranh giới persistence đồng bộ.

## 7. Tránh truy vấn database trong resolver nếu chỉ cần ID

Một cách triển khai dễ gặp là lấy username rồi gọi `userRepository.findByUsername()` mỗi lần `getCurrentAuditor()` được gọi. Điều này thêm truy vấn vào quá trình lifecycle của entity. Khi nhiều entity được tạo hoặc sửa, chi phí có thể tăng theo số lần gọi auditing.

Nghiêm trọng hơn, truy vấn từ trong callback có thể tương tác với cơ chế flush. Không thực hiện thao tác lưu, sửa user, gọi mạng hoặc nghiệp vụ phức tạp bên trong resolver. Nó nên đọc một ngữ cảnh đã có và chuyển sang định danh audit với chi phí nhỏ, hành vi ổn định.

Nếu thực sự chọn `AuditorAware<User>` và thuộc tính audit là quan hệ tới `User`, cần thiết kế entity reference, persistence unit, khóa ngoại và vòng đời user tương ứng. `EntityManager.getReference()` có thể hữu ích trong một số thiết kế, nhưng không được hiểu là bảo đảm tuyệt đối không truy vấn hay tự xác minh rằng ID người dùng hợp lệ.

Khi danh sách dữ liệu chỉ cần hiển thị tên người sửa, lưu ID rồi dùng projection hoặc truy vấn phục vụ màn hình có thể dễ kiểm soát hơn việc để mọi entity tự kéo cả đối tượng user. Lựa chọn quan hệ cần dựa vào nhu cầu truy cập dữ liệu và tính toàn vẹn, không chỉ để giảm một bước ánh xạ principal.

## 8. Kiểm thử bằng actor khác nhau và đọc lại sau flush

Kiểm tra cốt lõi gồm:

1. Alice tạo bản ghi: `createdBy` và `lastModifiedBy` đều là Alice khi `modifyOnCreate = true`.
2. Bob sửa bản ghi: người tạo giữ nguyên, người sửa chuyển thành Bob.
3. Không có authentication hoặc authentication anonymous: resolver từ chối theo chính sách.
4. Principal sai kiểu: không âm thầm chuyển thành chuỗi hoặc actor hệ thống.

Đoạn test dùng cơ sở dữ liệu kiểm thử riêng, `@DataJpaTest` và import cấu hình auditing. Không đặt thêm một `@EnableJpaAuditing` khác trong test nếu cấu hình đã được import. Dự án cần test starter và driver cơ sở dữ liệu kiểm thử phù hợp.

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
@Import(JpaAuditConfiguration.class)
class LearningNoteAuditingTest {
    @Autowired
    LearningNoteRepository notes;

    @Autowired
    EntityManager entityManager;

    @Autowired
    @Qualifier("currentAuditor")
    AuditorAware<String> currentAuditor;

    @AfterEach
    void clearSecurityContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void creationRecordsTheCurrentActor() {
        actAs("usr:alice");

        Long id = notes.saveAndFlush(new LearningNote("JPQL cơ bản")).getId();
        entityManager.clear();
        LearningNote stored = notes.findById(id).orElseThrow();

        assertThat(stored.getCreatedBy()).isEqualTo("usr:alice");
        assertThat(stored.getLastModifiedBy()).isEqualTo("usr:alice");
        assertThat(stored.getCreatedAt()).isNotNull();
        assertThat(stored.getLastModifiedAt()).isNotNull();
    }

    @Test
    void updateChangesOnlyTheLastActor() {
        actAs("usr:alice");
        LearningNote created =
            notes.saveAndFlush(new LearningNote("Tiêu đề ban đầu"));
        Long id = created.getId();
        Instant createdAt = created.getCreatedAt();
        entityManager.clear();

        actAs("usr:bob");
        LearningNote managed = notes.findById(id).orElseThrow();
        managed.rename("Tiêu đề đã biên tập");
        notes.flush();
        entityManager.clear();

        LearningNote updated = notes.findById(id).orElseThrow();
        assertThat(updated.getCreatedBy()).isEqualTo("usr:alice");
        assertThat(updated.getLastModifiedBy()).isEqualTo("usr:bob");
        assertThat(updated.getCreatedAt()).isEqualTo(createdAt);
        assertThat(updated.getTitle()).isEqualTo("Tiêu đề đã biên tập");
    }

    @Test
    void missingAuthenticationIsRejected() {
        SecurityContextHolder.clearContext();

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class);
    }

    @Test
    void anonymousAuthenticationIsRejected() {
        AnonymousAuthenticationToken anonymous =
            new AnonymousAuthenticationToken(
                "test-key",
                "anonymousUser",
                List.of(new SimpleGrantedAuthority("ROLE_ANONYMOUS"))
            );
        assertThat(anonymous.isAuthenticated()).isTrue();

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(anonymous);
        SecurityContextHolder.setContext(context);

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class);
    }

    @Test
    void anUnexpectedPrincipalTypeIsRejected() {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(new UsernamePasswordAuthenticationToken(
            "alice", "unused", List.of()
        ));
        SecurityContextHolder.setContext(context);

        assertThatThrownBy(currentAuditor::getCurrentAuditor)
            .isInstanceOf(MissingAuditActorException.class)
            .hasMessage("Unsupported principal type for auditing");
    }

    private void actAs(String subjectId) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(new UsernamePasswordAuthenticationToken(
            new ApplicationPrincipal(subjectId),
            "unused",
            List.of(new SimpleGrantedAuthority("ROLE_EDITOR"))
        ));
        SecurityContextHolder.setContext(context);
    }
}
```

Tạo authentication trực tiếp ở đây chỉ là cách dựng fixture cho test. Không dùng helper đó để xác thực request production. `@WithMockUser` mặc định tạo principal theo kiểu khác với `ApplicationPrincipal`, nên không phù hợp nguyên trạng với resolver này; có thể viết fixture hoặc `@WithSecurityContext` tùy biến theo principal thật.

Hai test persistence dùng `flush()` và `clear()` để kiểm tra giá trị đã được đồng bộ và đọc lại, thay vì chỉ nhìn đối tượng vừa truyền vào `save()`. Chúng vẫn nằm trong transaction mặc định của `@DataJpaTest` và thường rollback cuối test; chúng không chứng minh một giao dịch production đã commit thành công. Khi cần kiểm tra dữ liệu sau commit hoặc rollback giữa nhiều bước nghiệp vụ, bổ sung test với ranh giới transaction được kiểm soát riêng.

Ba test resolver xác minh quyết định về nguồn danh tính. Nên bổ sung một kiểm tra tích hợp đường ghi thiếu actor để chứng minh listener thực sự gọi resolver và transaction bị xử lý đúng khi exception phát sinh. Ngoài ra, kiểm tra tác vụ nền, thread pool và việc dọn context sau lỗi là cần thiết nếu ứng dụng có các đường thực thi đó.

## 9. Bulk update và SQL trực tiếp không tự có actor từ listener

Một câu JPQL bulk update đi trực tiếp theo điều kiện truy vấn, không cập nhật lần lượt từng entity được quản lý. Vì vậy, không trông chờ `@LastModifiedBy` được tự động gán cho mọi dòng chỉ vì lớp entity có `AuditingEntityListener`.

Ví dụ, nếu có yêu cầu đổi tiêu đề bằng bulk, phần cập nhật audit phải được biểu diễn trong chính câu lệnh hoặc cơ chế khác đã thiết kế. Khai báo sau là **phương án thay thế** cho đường cập nhật entity thông thường, không phải bước cần thêm vào service ở ví dụ trước:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update LearningNote n
       set n.title = :title,
           n.lastModifiedBy = :actor,
           n.lastModifiedAt = :changedAt,
           n.version = n.version + 1
     where n.id = :id
       and n.version = :expectedVersion
    """)
int renameInBulk(
    @Param("id") Long id,
    @Param("expectedVersion") Long expectedVersion,
    @Param("title") String title,
    @Param("actor") String actor,
    @Param("changedAt") Instant changedAt
);
```

Để dùng phương án này, repository cần các import `Modifying`, `Query`, `Param` tương ứng. Service phải mở transaction ghi, xác thực dữ liệu, lấy `actor` từ nguồn tin cậy và quyết định cách xử lý số lượng trả về. Không nhận `actor` tùy ý từ DTO. Điều kiện version và phép tăng version được viết tường minh vì bulk không tự áp dụng quy trình optimistic locking giống cập nhật entity thông thường.

Nếu kết quả là `0`, có thể bản ghi không tồn tại hoặc version không còn khớp; service cần quyết định cách phân biệt hoặc thông báo phù hợp. `flushAutomatically` và `clearAutomatically` tác động tới persistence context, không kích hoạt callback audit cho từng dòng của bulk.

Cần phân biệt truy vấn bulk khai báo với các phương thức delete suy diễn có thể nạp rồi xóa từng entity; lifecycle thực tế phụ thuộc cách thực thi. [Spring Data JPA: Modifying queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

Native SQL, JDBC, script vận hành và công cụ nhập dữ liệu ngoài ứng dụng cũng có thể bỏ qua cơ chế audit ở tầng JPA. Nếu mọi đường ghi đều phải có định danh, hãy thiết kế hợp đồng chung cho các đường đó hoặc cân nhắc cơ chế ở cơ sở dữ liệu phù hợp. Trigger cũng không tự biết người dùng nghiệp vụ chỉ từ tài khoản connection dùng chung.

## 10. Dữ liệu cũ, migration và tính nhất quán

Thêm `nullable = false` vào mapping không tự tạo được người tạo thật của hàng triệu dòng cũ. Một migration thường cần các bước riêng:

1. Thêm cột theo trạng thái phù hợp với dữ liệu đang có.
2. Xác định nguồn lịch sử đáng tin cậy nếu có.
3. Backfill những dòng xác định được actor.
4. Phân biệt rõ giá trị chưa biết với actor thực hiện migration.
5. Chỉ áp dụng ràng buộc bắt buộc sau khi dữ liệu đáp ứng được quy tắc.

Nếu không biết người tạo lịch sử, không gán một tài khoản quản trị rồi trình bày như người đó đã tạo dữ liệu. Có thể chọn một giá trị biểu thị chưa biết theo hợp đồng dữ liệu, hoặc giữ khả năng thiếu trong giai đoạn chuyển đổi; quyết định phải phản ánh trung thực mức thông tin đang có.

Bên cạnh đó, hãy quyết định điều gì xảy ra khi tài khoản bị xóa. Nếu audit lưu ID, hệ thống vẫn cần cách hiểu ý nghĩa của ID lịch sử. Nếu audit là khóa ngoại tới user, cần tránh cấu hình cascade làm việc xóa user kéo theo dữ liệu nghiệp vụ hoặc làm mất khả năng truy nguyên.

`@Version` và audit phục vụ hai việc khác nhau. Audit giải thích ai được ghi nhận ở lần thay đổi; version hỗ trợ phát hiện xung đột cập nhật. Có `lastModifiedBy` không ngăn hai người ghi đè dữ liệu của nhau. Ngược lại, một lần ghi thất bại do optimistic locking không được công bố là thay đổi đã commit chỉ vì một đối tượng trong bộ nhớ đã được gán người sửa.

## 11. Chẩn đoán theo từng lớp cấu hình

| Dấu hiệu | Điểm cần kiểm tra |
| --- | --- |
| Các trường audit không được gán | `@EnableJpaAuditing`, bean cấu hình có được nạp, listener có được đăng ký |
| Thời gian được gán nhưng actor thiếu | Bean `AuditorAware`, nguồn authentication và chính sách khi thiếu actor |
| Lỗi không tìm thấy hoặc không chọn được auditor | Tên `auditorAwareRef`, số bean cùng loại và generic của các thuộc tính |
| Principal sai kiểu | Kiểu authentication thật, custom `UserDetails`, JWT converter hoặc fixture test |
| Lưu ra `anonymousUser` | Chỉ kiểm tra `isAuthenticated()` hoặc chuyển `getName()` mà không xét anonymous |
| Sửa bởi người khác nhưng người tạo bị thay đổi | Mapping DTO, setter audit, merge entity detached hoặc câu SQL khác |
| Job bị lỗi thiếu actor | Job chưa có danh tính thực thi theo chính sách resolver |
| Actor của job trước xuất hiện ở job sau | Context không được dọn đúng khi dùng thread pool |
| Bulk update đổi dữ liệu nhưng actor vẫn cũ | Đường ghi bỏ qua lifecycle của entity và chưa cập nhật audit tường minh |
| Unit test đúng nhưng tích hợp sai | Chỉ gọi resolver trực tiếp, chưa kiểm tra listener và entity thật |

Khi debug, kiểm tra kiểu principal và ID đã chuẩn hóa nếu cần; tránh log token hoặc credentials. Cũng đừng suy ra lỗi auditing chỉ từ việc một lần gọi `save()` không tạo SQL update: entity có thể không có thay đổi thực sự và quá trình flush chưa diễn ra.

## 12. Bài tập áp dụng

1. Thay `String` bằng `UUID` cho định danh actor. Liệt kê các điểm phải đổi trong principal, `AuditorAware`, entity, schema và fixture.
2. Tạo một ghi chú bằng Alice rồi sửa bằng Bob. Đọc lại sau flush và clear, giải thích vì sao `createdBy` không được đổi thành Bob.
3. Cho một tác vụ scheduler ghi dữ liệu trong cùng ứng dụng web. Thiết kế nguồn actor cho scheduler và chứng minh actor không rò sang công việc tiếp theo trên cùng thread.
4. Chuyển một đường sửa sang JPQL bulk update. Chỉ ra nơi lấy actor, nơi đặt transaction, cách cập nhật thời gian và version, cùng cách xử lý dữ liệu cũ trong persistence context.
5. Một nhân viên nhập dữ liệu thay học viên qua job nền. Đề xuất các thuộc tính phân biệt chủ sở hữu, người khởi tạo và tiến trình thực thi, thay vì cố nhét tất cả vào `createdBy`.

Một thiết kế hoàn chỉnh cần giải thích được actor lấy từ đâu, định danh có ổn định không, trường hợp thiếu danh tính xử lý thế nào và những đường ghi nào đi qua JPA listener. Khi các quyết định này rõ ràng, `@CreatedBy`, `@LastModifiedBy` và `AuditorAware` mới cung cấp thông tin đáng tin cậy cho tầng truy cập dữ liệu.