# Tích hợp người thao tác với ngữ cảnh xác thực

Trong hệ thống nghiệp vụ thực tế, `@CreatedBy` và `@LastModifiedBy` chỉ có giá trị kiểm toán khi thông tin người thao tác được lấy từ ngữ cảnh xác thực đáng tin cậy của server thay vì dữ liệu do client gửi lên. Khi ứng dụng dùng Spring Security cùng Spring Data JPA, cầu nối chuẩn cho việc này là cài đặt `AuditorAware<T>` đọc `Authentication` từ `SecurityContextHolder`, lọc đúng trạng thái ẩn danh, trích xuất định danh ổn định của chủ thể và xử lý an toàn trường hợp luồng chạy nền không có người dùng đăng nhập.

---

## 1. Vì sao không lấy người thao tác từ DTO hay tham số dịch vụ

Một sai lầm phổ biến là thêm trường `createdBy` hoặc `updatedBy` vào request payload hoặc truyền `userId` qua từng hàm service để gán thủ công lên entity:

- **Rủi ro giả mạo**: Client có thể gửi tên hoặc ID của người khác trong JSON body nếu server tin tưởng tham số đầu vào.
- **Dễ bỏ sót ở các điểm ghi mới**: Mỗi endpoint, listener hoặc luồng xử lý mới phải nhớ truyền thêm tham số actor, làm tăng trùng lặp và dễ để `null` hoặc giá trị sai.
- **Lẫn ranh giới nghiệp vụ và hạ tầng**: Tầng domain không nên bị kéo theo chữ ký hàm chỉ để truyền metadata kiểm toán cho mọi thao tác lưu dữ liệu.

Với Spring Data JPA Auditing trên nền tảng Spring Boot 3.x và Spring Security 6.x, controller và service chỉ cần thực thi nghiệp vụ sau khi xác thực. Khi `EntityManager` thực hiện `persist` hoặc `merge`, `AuditingEntityListener` tự động gọi bean `AuditorAware<T>` để lấy actor hiện tại từ ngữ cảnh bảo mật.

---

## 2. Luồng tích hợp từ xác thực đến cột kiểm toán

```text
HTTP Request (Session / Bearer JWT)
   │
   ▼
Spring Security FilterChain
   └─ Xác thực token/session -> gán Authentication vào SecurityContextHolder
   │
   ▼
Controller / @Transactional Service
   └─ repository.save(entity)
   │
   ▼
Hibernate Flush -> AuditingEntityListener (@PrePersist / @PreUpdate)
   └─ gọi AuditorAware<T>.getCurrentAuditor()
         ├─ đọc SecurityContextHolder.getContext().getAuthentication()
         ├─ loại null, !isAuthenticated(), AnonymousAuthenticationToken
         └─ trích xuất actor ID (Long / UUID / String)
   │
   ▼
Gán @CreatedBy (khi tạo) và @LastModifiedBy (khi tạo & cập nhật)
```

Cơ chế này tách rõ hai trách nhiệm:
1. **Spring Security** chịu trách nhiệm xác minh danh tính qua filter chain và lưu `Authentication` vào `SecurityContext` gắn với thread hiện tại.
2. **Spring Data JPA (`AuditorAware<T>`)** chỉ đọc `SecurityContext` đã xác thực để điền metadata vào entity khi persistence context ghi thay đổi.

---

## 3. Triển khai `AuditorAware<T>` đúng chuẩn với Spring Security

### 3.1. Lọc trạng thái chưa xác thực và `AnonymousAuthenticationToken`

Khi dùng Spring Security mặc định với các endpoint public (ví dụ đăng ký tài khoản hoặc webhook có `permitAll()`), `AnonymousAuthenticationFilter` vẫn tạo ra một `AnonymousAuthenticationToken` có `isAuthenticated() == true` và `getName()` trả về chuỗi `"anonymousUser"`. Nếu cài đặt `AuditorAware` chỉ kiểm tra `auth != null && auth.isAuthenticated()`, hệ thống sẽ vô tình ghi `"anonymousUser"` vào cơ sở dữ liệu như thể đó là một người dùng thật.

Cách cài đặt an toàn cho Spring Security 6.x:

```java
package com.example.audit.security;

import java.util.Optional;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public class SpringSecurityAuditorAware implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        if (authentication == null
            || !authentication.isAuthenticated()
            || authentication instanceof AnonymousAuthenticationToken) {
            return Optional.empty();
        }

        return Optional.ofNullable(extractActorId(authentication));
    }

    private String extractActorId(Authentication authentication) {
        Object principal = authentication.getPrincipal();
        if (principal instanceof AuthenticatedUser user) {
            return user.id();
        }
        return authentication.getName();
    }
}
```

Và cấu hình tách riêng auditing khỏi lớp `@SpringBootApplication` chính:

```java
package com.example.audit.config;

import com.example.audit.security.SpringSecurityAuditorAware;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(auditorAwareRef = "auditorAware")
public class JpaAuditingConfig {

    @Bean
    public AuditorAware<String> auditorAware() {
        return new SpringSecurityAuditorAware();
    }
}
```

### 3.2. Chọn đúng kiểu định danh và dữ liệu của principal

Tùy mô hình xác thực trong hệ thống, thông tin actor nằm ở các dạng principal khác nhau:

| Cơ chế xác thực | Kiểu `principal` phổ biến | Trường nên lưu làm auditor | Lưu ý |
|---|---|---|---|
| Form login / custom `UserDetails` | Lớp custom implements `UserDetails` | `userId` (`Long`, `UUID`, `String`) | Tránh dùng email/username nếu người dùng có thể đổi sau này |
| OAuth2 Resource Server (JWT) | `org.springframework.security.oauth2.jwt.Jwt` | `jwt.getSubject()` hoặc claim `user_id` | Kiểm tra claim không rỗng; `auth.getName()` mặc định trả `sub` |
| API Key / Service account | `Authentication` nội bộ riêng | `serviceId` hoặc `client_id` | Phân biệt rõ tài khoản người dùng với client máy-gọi-máy |
| `WithMockUser` trong test | `org.springframework.security.core.userdetails.User` | `authentication.getName()` | Hữu ích cho test đơn giản; test custom ID cần custom security context |

Ví dụ trích xuất `UUID` từ `Jwt` hoặc custom `UserDetails`:

```java
public class UuidSecurityAuditorAware implements AuditorAware<UUID> {

    @Override
    public Optional<UUID> getCurrentAuditor() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated() || auth instanceof AnonymousAuthenticationToken) {
            return Optional.empty();
        }

        Object principal = auth.getPrincipal();
        if (principal instanceof AuthenticatedUserPrincipal customUser) {
            return Optional.ofNullable(customUser.getUserId());
        }
        if (principal instanceof Jwt jwt) {
            return Optional.ofNullable(jwt.getSubject()).map(UUID::fromString);
        }
        return Optional.empty();
    }
}
```

---

## 4. Ba cạm bẫy thiết kế khi gắn `AuditorAware` với ngữ cảnh xác thực

### 4.1. Dùng `username`/`email` hay `userId` bất biến?

- Nếu lưu `email` hoặc `username` có thể chỉnh sửa, dữ liệu cũ trong `@CreatedBy` sẽ trỏ tới tên cũ trong khi tài khoản hiện tại mang tên mới, gây khó đối chiếu lịch sử.
- Nếu lưu `userId` bất biến (`Long`, `UUID` hoặc OIDC `sub`), dấu vết kiểm toán luôn khớp với một tài khoản duy nhất, ngay cả khi người dùng đổi tên hiển thị hoặc email.
- Tuy nhiên, nếu màn hình quản trị cần hiển thị tên người sửa ngay lập tức mà không join bảng `users`, nhiều hệ thống chọn lưu `userId` làm khóa truy vết chuẩn và join/cache tên hiển thị ở tầng đọc.

### 4.2. Không dùng entity JPA `User` làm kiểu trả về của `AuditorAware` trừ khi cân nhắc kỹ

Spring Data JPA hỗ trợ khai báo `@CreatedBy @ManyToOne private User createdBy;` cùng `AuditorAware<User>`, nhưng cách này thường gây lỗi khó lường trong thực tế:

- **Lỗi `LazyInitializationException` hoặc `DetachedEntity`**: `User` đặt trong `Authentication` của `SecurityContext` thường tách khỏi `EntityManager` của request hiện tại.
- **Kích hoạt truy vấn hoặc `StackOverflowError` khi flush**: Khi `AuditorAware<User>` truy vấn lại `UserRepository` ngay bên trong JPA lifecycle callback (`@PrePersist` / `@PreUpdate`), Hibernate có thể mở vòng flush lồng nhau hoặc phát sinh `StackOverflowError` nếu bản thân `User` cũng có auditing hoặc flush auto được kích hoạt! Nếu buộc phải ánh xạ quan hệ, hãy chỉ lấy proxy bằng `entityManager.getReference(User.class, userId)` hoặc tốt hơn hết là lưu **scalar ID** (`Long`, `UUID`, `String`).

### 4.3. Lệch kiểu giữa `AuditorAware<T>` và cột entity

Nếu entity khai báo `@CreatedBy private Long createdBy;` nhưng bean lại là `AuditorAware<String>`, Spring Data không tự ép chuỗi thành số trong mọi tình huống và sẽ ném lỗi khi gán thuộc tính hoặc khi ánh xạ kiểu Hibernate. Luôn bảo đảm kiểu generic `T` của `AuditorAware<T>` trùng khớp hoàn toàn với kiểu trường `@CreatedBy` và `@LastModifiedBy` trong `@MappedSuperclass` hoặc entity.

---

## 5. Khi không có người dùng đăng nhập: luồng nền, `@Async` và `NOT NULL`

Một ứng dụng hiếm khi chỉ có request HTTP đã đăng nhập. Khi hệ thống chạy:
- `@Scheduled` cron job,
- Kafka / RabbitMQ consumer,
- `CommandLineRunner` / seed dữ liệu,
- Phương thức đánh dấu `@Async`,
- Endpoint public không yêu cầu đăng nhập (ví dụ tạo tài khoản mới),

`SecurityContextHolder.getContext().getAuthentication()` mặc định trả về `null` (hoặc `AnonymousAuthenticationToken`).

### 5.1. Rủi ro `DataIntegrityViolationException` khi cột kiểm toán đặt `nullable = false`

Nếu entity quy định:

```java
@CreatedBy
@Column(name = "created_by", nullable = false, updatable = false)
private String createdBy;
```

nhưng `AuditorAware.getCurrentAuditor()` trả `Optional.empty()`, Hibernate sẽ gửi câu `INSERT` với `created_by = null` và cơ sở dữ liệu lập tức ném lỗi ràng buộc `NOT NULL`.

Bạn có hai chiến lược rõ ràng để chọn theo yêu cầu kiểm toán:

1. **Cho phép `nullable = true` ở DB cho thao tác vô danh, hoặc tách luồng hệ thống tường minh**: Khi chính sách yêu cầu phân biệt "không có user đăng nhập" với "tác vụ hệ thống", cho phép `null` hoặc cung cấp giá trị riêng như `"SYSTEM"` chỉ khi ngữ cảnh nền thực sự được khai báo rõ.
2. **Dùng fallback có kiểm soát hoặc scoped actor context**:

```java
public Optional<String> getCurrentAuditor() {
    Authentication auth = SecurityContextHolder.getContext().getAuthentication();
    if (auth != null && auth.isAuthenticated()
        && !(auth instanceof AnonymousAuthenticationToken)) {
        return Optional.ofNullable(auth.getName());
    }
    return Optional.ofNullable(SystemActorContext.currentActor().orElse(null));
}
```

Không nên âm thầm trả `"SYSTEM"` cho **mọi** trường hợp `auth == null` nếu ứng dụng có endpoint HTTP cấu hình sai bảo mật: khi đó lỗi thiếu xác thực bị che giấu thành dữ liệu hợp lệ mang tên `"SYSTEM"`.

### 5.2. Truyền ngữ cảnh qua `@Async` và Executor

`SecurityContextHolder` mặc định dùng chiến lược `MODE_THREADLOCAL`, nên tác vụ chạy trên thread pool của `@Async` sẽ mất `Authentication` của HTTP thread gốc.

Thay vì đổi sang `MODE_INHERITABLETHREADLOCAL` (dễ rò rỉ `SecurityContext` giữa các task khi thread trong pool được tái sử dụng!), hãy bọc executor bằng `DelegatingSecurityContextAsyncTaskExecutor` của Spring Security:

```java
@Configuration
@EnableAsync
public class AsyncSecurityConfig implements AsyncConfigurer {

    @Override
    public Executor getAsyncExecutor() {
        ThreadPoolTaskExecutor delegate = new ThreadPoolTaskExecutor();
        delegate.setCorePoolSize(4);
        delegate.setMaxPoolSize(16);
        delegate.setQueueCapacity(100);
        delegate.setThreadNamePrefix("app-async-");
        delegate.initialize();
        return new DelegatingSecurityContextAsyncTaskExecutor(delegate);
    }
}
```

Nhờ wrapper này, Spring Security sao chép `SecurityContext` sang thread thực thi tại thời điểm submit task và tự động `clearContext()` khi task kết thúc, tránh rò rỉ danh tính người dùng sang tác vụ kế tiếp.

---

## 6. Ảnh hưởng tới `@WebMvcTest`, `@DataJpaTest` và cách viết test chuẩn

### 6.1. Tách `@EnableJpaAuditing` khỏi lớp `@SpringBootApplication`

Nếu đặt `@EnableJpaAuditing` trực tiếp trên lớp `@SpringBootApplication`, các bài kiểm thử slice như `@WebMvcTest` vẫn tải lớp ứng dụng chính nhưng **không** tạo `EntityManagerFactory` hay JPA metamodel. Kết quả là Spring context khởi động lỗi với thông báo liên quan tới `jpaAuditingHandler` hoặc `JPA metamodel must not be empty`.

Luôn đặt `@EnableJpaAuditing` ở lớp `@Configuration` riêng như `JpaAuditingConfig`. Khi đó:
- `@WebMvcTest` loại bỏ được cấu hình JPA tự nhiên mà không cần mock `jpaMappingContext`.
- `@DataJpaTest` chỉ cần `@Import(JpaAuditingConfig.class)` để kích hoạt auditing khi test persistence.

### 6.2. Kiểm thử tích hợp với `@WithMockUser` và `SecurityContextHolder`

Khi test `AuditorAware` cùng `@DataJpaTest`, chú ý **dọn sạch `SecurityContextHolder` sau mỗi test** nếu bạn thiết lập context thủ công, tránh ảnh hưởng chéo giữa các test case cùng chạy trên một thread:

```java
@DataJpaTest
@Import(JpaAuditingConfig.class)
class DocumentAuditingTest {

    @Autowired
    private DocumentRepository documentRepository;

    @AfterEach
    void tearDown() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void setsCreatedByAndLastModifiedByFromAuthenticatedUser() {
        authenticateAs("user-101");

        Document saved = documentRepository.saveAndFlush(new Document("Spec v1"));
        assertThat(saved.getCreatedBy()).isEqualTo("user-101");
        assertThat(saved.getLastModifiedBy()).isEqualTo("user-101");

        authenticateAs("reviewer-202");
        saved.rename("Spec v2");
        Document updated = documentRepository.saveAndFlush(saved);

        assertThat(updated.getCreatedBy()).isEqualTo("user-101");
        assertThat(updated.getLastModifiedBy()).isEqualTo("reviewer-202");
    }

    @Test
    void ignoresAnonymousAuthenticationToken() {
        AnonymousAuthenticationToken anonymous = new AnonymousAuthenticationToken(
            "key",
            "anonymousUser",
            AuthorityUtils.createAuthorityList("ROLE_ANONYMOUS")
        );
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(anonymous);
        SecurityContextHolder.setContext(context);

        Document saved = documentRepository.saveAndFlush(new Document("Public Draft"));
        assertThat(saved.getCreatedBy()).isNull();
    }

    private void authenticateAs(String actorId) {
        var auth = new UsernamePasswordAuthenticationToken(
            actorId,
            "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER")
        );
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(auth);
        SecurityContextHolder.setContext(context);
    }
}
```

Lưu ý cách viết `SecurityContextHolder.createEmptyContext()` thay vì sửa trực tiếp `SecurityContextHolder.getContext()`: đây là thực hành khuyến nghị trong Spring Security 6 để tránh race condition khi nhiều luồng chia sẻ tham chiếu `SecurityContext`.

---

## 7. Tóm tắt lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân gốc | Cách khắc phục |
|---|---|---|
| Cột `created_by` ghi chữ `"anonymousUser"` | `AuditorAware` không loại `AnonymousAuthenticationToken` | Kiểm tra `!(auth instanceof AnonymousAuthenticationToken)` và trả `Optional.empty()` |
| `@WebMvcTest` lỗi `JPA metamodel must not be empty` | `@EnableJpaAuditing` đặt trên `@SpringBootApplication` | Tách `@EnableJpaAuditing` sang `@Configuration` riêng |
| Lỗi `NOT NULL` trên `created_by` ở job nền | Job không có `SecurityContext`, `AuditorAware` trả `Optional.empty()` | Cấu hình `AuditActorContext` tường minh cho job hoặc cho phép nullable có chủ đích |
| Tác vụ `@Async` ghi `created_by = null` | `ThreadLocal` không tự truyền qua thread pool | Dùng `DelegatingSecurityContextAsyncTaskExecutor` |
| `StackOverflowError` khi save entity | `AuditorAware` truy vấn lại JPA repository gây flush lồng nhau | Lấy ID trực tiếp từ `Principal` / `Jwt` trong `SecurityContext` thay vì query DB |
| Test chạy đơn lẻ pass nhưng chạy cả suite fail | Thiết lập `SecurityContextHolder` không gọi `clearContext()` ở `@AfterEach` | Dùng `createEmptyContext()` và `SecurityContextHolder.clearContext()` sau mỗi test |

---

## 8. Checklist kiểm tra nhanh trước khi lên production

- [ ] `AuditorAware<T>` khớp chính xác kiểu dữ liệu với `@CreatedBy` và `@LastModifiedBy`.
- [ ] `getCurrentAuditor()` đọc từ `SecurityContextHolder`, không đọc từ request body/header chưa xác thực.
- [ ] Đã loại `null`, `!isAuthenticated()`, và `AnonymousAuthenticationToken`.
- [ ] Ưu tiên định danh bất biến (`userId` / `sub`) thay vì tên hiển thị có thể đổi.
- [ ] Không query DB bên trong `AuditorAware` để tránh đệ quy flush hoặc N+1.
- [ ] `@EnableJpaAuditing` đặt trong `@Configuration` tách biệt với `@SpringBootApplication`.
- [ ] Đã xác định rõ chính sách actor cho `@Scheduled`, consumer và `@Async`.
- [ ] Test xác minh cả user tạo/sửa khác nhau, anonymous token và dọn sạch `SecurityContextHolder`.

---

## Tài liệu tham khảo

- [Spring Data JPA — Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html)
- [Spring Security — SecurityContextHolder & ThreadLocal](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html#servlet-authentication-securitycontextholder)
- [Spring Security — Concurrency Support (`DelegatingSecurityContextAsyncTaskExecutor`)](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Spring Security — Testing Method & Context Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
