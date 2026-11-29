# Phân biệt sự kiện thao tác dữ liệu với cơ chế auditing cần cấu hình riêng

Spring Data KeyValue có thể phát sự kiện khi template chèn hoặc cập nhật một entity. Những sự kiện như `KeyValueEvent.BeforeInsertEvent`, `KeyValueEvent.AfterInsertEvent`, `KeyValueEvent.BeforeUpdateEvent` và `KeyValueEvent.AfterUpdateEvent` cho biết một thao tác dữ liệu đang diễn ra ở giai đoạn nào. Chúng hữu ích để quan sát, ghi log hoặc gắn xử lý phụ trợ vào luồng thao tác.

Auditing giải quyết một câu hỏi khác: **ai đã tạo hoặc sửa entity, và việc đó xảy ra lúc nào?** Spring Data Commons cung cấp metadata như `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate` và `@LastModifiedDate`, cùng các thành phần như `AuditorAware` và `DateTimeProvider`. Để các trường này tự động được điền, ứng dụng phải đăng ký auditing infrastructure phù hợp với store đang dùng. Chỉ khai báo annotation hoặc lắng nghe event không tự động kích hoạt toàn bộ cơ chế auditing.

## 1. Hai cơ chế có mục đích khác nhau

| Cơ chế | Trả lời câu hỏi | Thành phần điển hình | Kết quả |
|---|---|---|---|
| Lifecycle event | Thao tác insert/update nào đang xảy ra và ở thời điểm nào? | `KeyValueEvent.BeforeInsertEvent`, `AfterInsertEvent`, `BeforeUpdateEvent`, `AfterUpdateEvent` | Phát tín hiệu để listener quan sát hoặc xử lý. |
| Auditing | Ai tạo/sửa entity và thời điểm tạo/sửa là khi nào? | `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, `@LastModifiedDate`, `AuditorAware`, `DateTimeProvider` | Điền metadata kiểm toán vào entity trước khi lưu. |

Ví dụ, `AfterUpdateEvent` cho biết template vừa hoàn tất thao tác update theo luồng của adapter. Nó không tự ghi `lastModifiedAt` hoặc `lastModifiedBy` vào entity. Muốn lưu những giá trị đó, ứng dụng cần auditing infrastructure hoặc một xử lý trước ghi được cấu hình có chủ đích.

Lifecycle event cũng có thể được dùng để tự xây một cơ chế auditing đơn giản. Khi đó, chính listener của ứng dụng sẽ đọc actor và thời gian rồi cập nhật các trường trước khi adapter ghi dữ liệu. Đây là tích hợp do ứng dụng chịu trách nhiệm; không nên nhầm nó với việc annotation auditing đã tự hoạt động.

## 2. Metadata auditing của Spring Data Commons

Spring Data Commons định nghĩa các annotation phổ biến sau:

| Annotation | Ý nghĩa |
|---|---|
| `@CreatedBy` | Người dùng hoặc actor tạo entity. |
| `@LastModifiedBy` | Người dùng hoặc actor sửa entity gần nhất. |
| `@CreatedDate` | Thời điểm tạo entity. |
| `@LastModifiedDate` | Thời điểm sửa entity gần nhất. |

Ví dụ một entity có metadata auditing:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("documents")
public class Document {

    @Id
    private String id;

    private String title;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    // Constructor, getter và setter được lược bỏ.
}
```

Các annotation mô tả ý nghĩa của property cho auditing infrastructure. Chúng không phải setter tự động và không tự lấy user hiện tại hoặc đồng hồ hệ thống nếu chưa có infrastructure được đăng ký.

Các kiểu thời gian được Spring Data Commons hỗ trợ gồm các kiểu ngày giờ JDK, `long`, `Long`, `java.util.Date` và `Calendar`. Hãy kiểm tra kiểu dữ liệu được hỗ trợ trong phiên bản Spring Data đang dùng nếu entity sử dụng kiểu tùy chỉnh.

## 3. AuditorAware và DateTimeProvider

Auditing cần hai nguồn thông tin:

- **Actor hiện tại:** `AuditorAware<T>` cung cấp người dùng hoặc tiến trình đang thực hiện thao tác. Kiểu `T` phải tương thích với property được đánh dấu `@CreatedBy` và `@LastModifiedBy`.
- **Thời gian hiện tại:** `DateTimeProvider` cung cấp thời điểm để ghi vào các property ngày giờ. Mặc định Spring Data Commons dùng `CurrentDateTimeProvider`; ứng dụng có thể cung cấp provider khác khi cấu hình auditing.

Ví dụ `AuditorAware` đơn giản cho ứng dụng có actor được xác định ở tầng bảo mật:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Component;

@Component
class CurrentActorProvider implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        // Lấy actor từ SecurityContext hoặc request context đã xác thực.
        return Optional.of("service-user");
    }
}
```

`"service-user"` chỉ là giá trị minh họa. Trong ứng dụng thật, không lấy `createdBy` hoặc `lastModifiedBy` trực tiếp từ một trường request do client tự khai báo. Actor phải đến từ nguồn danh tính đã xác thực, hoặc một định danh hệ thống được ứng dụng kiểm soát.

Nếu ứng dụng chỉ cần thời gian tạo/sửa mà không cần lưu người thực hiện, không bắt buộc phải cung cấp `AuditorAware`. Nếu cần ghi người tạo hoặc người sửa, phải có nguồn actor tương ứng.

## 4. Auditing phải được kích hoạt riêng theo store

Spring Data Commons yêu cầu auditing infrastructure được đăng ký bằng cấu hình annotation hoặc XML. Cách bật cụ thể phụ thuộc module dữ liệu. Ví dụ, JPA có `@EnableJpaAuditing`; các module khác có annotation cấu hình riêng của chúng.

Với Spring Data KeyValue, cần phân biệt rõ:

- `@EnableMapRepositories` kích hoạt Map repositories và cấu hình việc tạo repository.
- `KeyValueTemplate` hỗ trợ phát application event qua `ApplicationEventPublisher`.
- Các khả năng trên không đồng nghĩa auditing metadata đã được tự động điền.

Tài liệu Spring Data KeyValue hiện hành trình bày auditing ở phần Spring Data Commons dùng chung và yêu cầu xem cấu hình riêng theo store. Không nên tự suy ra có một annotation `@EnableKeyValueAuditing` chỉ từ việc module có `@CreatedDate` hoặc `@CreatedBy`. Hãy xác minh annotation/callback thực sự có trong phiên bản và adapter dự án đang sử dụng. Cũng không dùng `@EnableJpaAuditing` hoặc annotation của module khác để cấu hình Map adapter.

Nếu không có auditing integration riêng cho adapter KeyValue đang dùng, có hai hướng rõ ràng:

1. Cập nhật audit fields trong service trước khi gọi `insert` hoặc `update`.
2. Tự kết nối auditing với lifecycle event trước ghi của `KeyValueTemplate`, như ví dụ ở phần sau.

## 5. Lifecycle event của KeyValueTemplate

Các event KeyValue là nested class bên trong `KeyValueEvent`, thuộc package `org.springframework.data.keyvalue.core.event`. Ví dụ:

```java
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
```

Các event ghi dữ liệu thường dùng:

| Thao tác | Event trước | Event sau |
|---|---|---|
| Insert | `KeyValueEvent.BeforeInsertEvent` | `KeyValueEvent.AfterInsertEvent` |
| Update | `KeyValueEvent.BeforeUpdateEvent` | `KeyValueEvent.AfterUpdateEvent` |

`BeforeInsertEvent` và `BeforeUpdateEvent` có `getPayload()` để lấy entity liên quan. Payload có thể null theo hợp đồng API, vì vậy listener nên kiểm tra null trước khi sử dụng. Event cũng mang thông tin key, keyspace và kiểu entity để listener có thể lọc đúng đối tượng.

`KeyValueTemplate` triển khai `ApplicationEventPublisherAware`. Khi template được Spring quản lý trong `ApplicationContext`, Spring có thể inject `ApplicationEventPublisher`. `setEventTypesToPublish(...)` cho phép giới hạn những event type được phát; truyền `null` hoặc tập rỗng sẽ tắt việc phát event theo API của template.

Nếu tự tạo template ngoài Spring context, bạn phải kết nối publisher phù hợp nếu muốn listener nhận được event. Nếu template đã cấu hình lọc event, hãy chắc chắn các event trước ghi mà listener cần vẫn nằm trong danh sách được phát.

Ví dụ cấu hình template chỉ phát hai event trước ghi để listener auditing xử lý:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(keyValueTemplateRef = "keyValueTemplate")
class MapConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.BeforeInsertEvent.class,
                KeyValueEvent.BeforeUpdateEvent.class
        ));
        return template;
    }
}
```

Vì `KeyValueTemplate` là bean do Spring quản lý và triển khai `ApplicationEventPublisherAware`, container sẽ inject publisher vào bean. `keyValueTemplateRef` bảo đảm Map repositories dùng đúng template đã cấu hình. Nếu dùng template mặc định do registrar tạo, hãy kiểm tra cách cấu hình tương ứng trong phiên bản đang dùng.

## 6. Tự điền audit fields bằng listener trước ghi

Với adapter KeyValue chưa có auditing integration riêng, có thể dùng `BeforeInsertEvent` và `BeforeUpdateEvent` để cập nhật metadata ngay trước thao tác adapter. Ví dụ sau dùng một interface để xác định entity nào cần audit:

```java
import java.time.Instant;

interface AuditedRecord {

    void setCreatedAt(Instant value);
    void setCreatedBy(String value);
    void setLastModifiedAt(Instant value);
    void setLastModifiedBy(String value);
}
```

Entity có thể triển khai interface này:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("documents")
public class Document implements AuditedRecord {

    @Id
    private String id;

    private String title;
    private Instant createdAt;
    private String createdBy;
    private Instant lastModifiedAt;
    private String lastModifiedBy;

    @Override
    public void setCreatedAt(Instant value) { this.createdAt = value; }

    @Override
    public void setCreatedBy(String value) { this.createdBy = value; }

    @Override
    public void setLastModifiedAt(Instant value) { this.lastModifiedAt = value; }

    @Override
    public void setLastModifiedBy(String value) { this.lastModifiedBy = value; }

    // Getter và constructor được lược bỏ.
}
```

Listener cập nhật các trường theo loại thao tác:

```java
import java.time.Clock;
import java.time.Instant;

import org.springframework.context.event.EventListener;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.stereotype.Component;

@Component
class KeyValueAuditListener {

    private final AuditorAware<String> auditorAware;
    private final Clock clock;

    KeyValueAuditListener(AuditorAware<String> auditorAware, Clock clock) {
        this.auditorAware = auditorAware;
        this.clock = clock;
    }

    @EventListener
    public void beforeInsert(KeyValueEvent.BeforeInsertEvent<?> event) {
        if (event.getPayload() instanceof AuditedRecord record) {
            Instant now = clock.instant();
            String actor = currentActor();

            record.setCreatedAt(now);
            record.setCreatedBy(actor);
            record.setLastModifiedAt(now);
            record.setLastModifiedBy(actor);
        }
    }

    @EventListener
    public void beforeUpdate(KeyValueEvent.BeforeUpdateEvent<?> event) {
        if (event.getPayload() instanceof AuditedRecord record) {
            record.setLastModifiedAt(clock.instant());
            record.setLastModifiedBy(currentActor());
        }
    }

    private String currentActor() {
        return auditorAware.getCurrentAuditor().orElse("system");
    }
}
```

Đây là cơ chế auditing do ứng dụng tự xây. Giá trị fallback `"system"` là một lựa chọn chính sách; ứng dụng có thể chọn cách xử lý khác khi không xác định được actor. Điểm quan trọng là giữ `createdAt` và `createdBy` khi update, chỉ thay `lastModifiedAt` và `lastModifiedBy`.

Ví dụ dùng entity mutable vì listener sửa trực tiếp object nhận được qua event payload. Nếu entity bất biến, listener không thể trả một instance mới thay thế payload qua chữ ký `@EventListener` thông thường. Khi đó, hãy tạo entity mới đã có audit metadata trong service trước khi gọi template, hoặc triển khai callback/hook tùy chỉnh có khả năng trả lại instance đã biến đổi.

## 7. Vì sao phải xử lý ở event trước ghi?

Nếu mục tiêu là lưu audit metadata cùng entity, các trường phải được cập nhật trước khi adapter ghi dữ liệu:

```text
Service
  |
  v
KeyValueTemplate.insert/update
  |
  v
BeforeInsertEvent / BeforeUpdateEvent
  |
  v
Audit listener cập nhật metadata
  |
  v
KeyValueAdapter ghi entity
  |
  v
AfterInsertEvent / AfterUpdateEvent
```

Listener sau ghi phù hợp để quan sát kết quả, ghi metric hoặc phát tín hiệu nội bộ. Nếu chỉ cập nhật `lastModifiedAt` trong `AfterUpdateEvent`, thay đổi đó xảy ra sau thao tác ghi và có thể chưa được lưu cùng entity. Muốn ghi lại lần nữa, listener phải gọi một thao tác ghi khác; việc này dễ tạo vòng lặp event và không nên làm một cách vô điều kiện.

## 8. Repository save và event thực tế

Repository `save(entity)` là abstraction theo miền. Việc nó dẫn tới insert hay update phụ thuộc cách repository xác định entity mới/cũ và implementation của phiên bản đang dùng. Khi auditing dựa trên hai event này, listener cần xử lý cả hai đường:

- Entity mới được lưu qua insert: đặt cả created fields và modified fields.
- Entity đã tồn tại được lưu qua update: giữ nguyên created fields, cập nhật modified fields.

Không nên chỉ kiểm tra tên phương thức `save` rồi mặc định luôn có `BeforeInsertEvent`. Hãy xác nhận quy tắc `isNew`/ID và test event thực tế khi lưu entity mới cũng như entity đã tồn tại.

Nếu ứng dụng gọi trực tiếp adapter thay vì đi qua `KeyValueTemplate`, đừng mặc định application event của template sẽ được phát. Tương tự, các thao tác bulk hoặc đường ghi tùy chỉnh cần được kiểm tra riêng để bảo đảm audit metadata không bị bỏ sót.

## 9. Những giới hạn và rủi ro cần quản lý

**Event không phải transaction hook.** `AfterInsertEvent` hoặc `AfterUpdateEvent` chỉ cho biết thao tác template đã qua bước adapter tương ứng. Nó không tự bảo đảm commit, durability, replication hoặc rollback.

**Listener có thể làm thay đổi thời gian ghi.** Listener đồng bộ chạy trong luồng publish event và có thể kéo dài thao tác ghi. Giữ logic audit ngắn, tránh gọi dịch vụ từ xa trong listener trước ghi.

**Listener lỗi có thể ảnh hưởng luồng ghi.** Nếu listener trước ghi ném exception, thao tác có thể không tiếp tục tới adapter. Nếu listener sau ghi ném exception, dữ liệu có thể đã được adapter thay đổi trước khi caller nhận lỗi. Cần kiểm thử và xác định chính sách xử lý.

**Không ghi lại cùng entity vô điều kiện từ listener.** Gọi `insert` hoặc `update` trong listener của chính event đó có thể phát thêm event và tạo vòng lặp.

**Auditing không thay thế audit trail.** Bốn trường created/modified chỉ giữ trạng thái gần nhất. Nếu cần lịch sử đầy đủ từng lần thay đổi, hãy lưu bản ghi audit riêng hoặc dùng event log có schema và chính sách retention rõ ràng.

**Map adapter không có độ bền sau khi tiến trình dừng.** Audit fields có thể được điền đúng trong object và Map đang chạy, nhưng vẫn mất cùng dữ liệu khi Map trong bộ nhớ bị giải phóng. Muốn lưu audit lâu dài, backend phải có persistence phù hợp.

## 10. Kiểm thử auditing và lifecycle event

Nên kiểm thử các tình huống sau với cùng `ApplicationContext`, `KeyValueTemplate` và adapter:

1. Insert entity mới: `createdAt`, `createdBy`, `lastModifiedAt`, `lastModifiedBy` đều được điền.
2. Update entity: `createdAt` và `createdBy` giữ nguyên; hai trường last-modified thay đổi.
3. Entity không triển khai `AuditedRecord`: listener bỏ qua an toàn.
4. Payload null: listener không ném `NullPointerException`.
5. Không có actor: fallback hoặc chính sách lỗi được áp dụng nhất quán.
6. Template bị cấu hình tắt event: test xác nhận listener không được gọi và tài liệu cấu hình ghi rõ hệ quả.
7. Repository save entity mới và entity cũ: xác nhận event insert/update tương ứng trong phiên bản đang dùng.
8. Listener ném exception: xác định thao tác adapter đã xảy ra hay chưa.

Có thể inject một `Clock` cố định trong test để kiểm tra thời gian chính xác:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.Clock;

@Bean
Clock auditClock() {
    return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
    );
}
```

Với test update, dùng một thời điểm khác hoặc thay clock trong fixture để xác nhận `lastModifiedAt` thay đổi trong khi `createdAt` được giữ nguyên. Không dùng `Thread.sleep` để kiểm tra thời gian; clock cố định giúp test nhanh và xác định.

## 11. Bài tập và checklist

**Bài 1 — Phân biệt event và audit metadata:** tạo listener ghi log `BeforeInsertEvent`/`AfterInsertEvent`, sau đó giải thích vì sao các trường `createdAt` không tự thay đổi chỉ vì listener đã nhận event.

**Bài 2 — Audit insert:** tạo `AuditedRecord`, `AuditorAware` và listener trước insert. Xác nhận created và modified metadata có cùng giá trị lúc tạo.

**Bài 3 — Audit update:** cập nhật entity đã lưu. Xác nhận created fields được giữ nguyên và modified fields được cập nhật.

**Bài 4 — Event publishing:** cấu hình template chỉ phát hai event trước ghi cần thiết; kiểm tra các event sau ghi không còn được phát và giải thích vì sao điều đó không ảnh hưởng đến việc cập nhật audit fields.

**Bài 5 — Immutable entity:** thiết kế một entity bất biến và so sánh cách cập nhật audit metadata trong service với cách listener sửa mutable object.

**Bài 6 — Lịch sử thay đổi:** mở rộng ví dụ để ghi một bản ghi audit riêng cho mỗi lần update; thiết kế ID, thời gian, actor và nội dung thay đổi cần lưu.

- [ ] Tôi phân biệt được lifecycle event với auditing metadata.
- [ ] Tôi biết `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate` và `@LastModifiedDate` chỉ có tác dụng khi auditing infrastructure được kích hoạt.
- [ ] Tôi hiểu vai trò của `AuditorAware` và `DateTimeProvider`.
- [ ] Tôi không nhầm `@EnableMapRepositories` với cấu hình auditing.
- [ ] Tôi biết event KeyValue là nested class của `KeyValueEvent`.
- [ ] Tôi kiểm tra `KeyValueTemplate` có publisher và event types phù hợp.
- [ ] Tôi cập nhật audit fields trước thao tác ghi.
- [ ] Tôi giữ nguyên created metadata khi update.
- [ ] Tôi kiểm thử entity mới, entity cũ, actor vắng mặt và listener lỗi.
- [ ] Tôi không xem event là transaction commit hoặc bảo đảm durability.

Lifecycle event cho biết thao tác KeyValue đang diễn ra; auditing ghi lại ai và khi nào dữ liệu được tạo hoặc sửa. Khi cần audit metadata, hãy cấu hình auditing infrastructure tương thích với store hoặc chủ động tích hợp qua event trước ghi. Việc tách bạch hai trách nhiệm này giúp dữ liệu kiểm toán được điền có chủ đích, dễ kiểm thử và không phụ thuộc vào giả định rằng event tự động cập nhật entity.

## Tài liệu tham khảo

- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/auditing.html)
- [Spring Data KeyValue — KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — BeforeInsertEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.BeforeInsertEvent.html)
