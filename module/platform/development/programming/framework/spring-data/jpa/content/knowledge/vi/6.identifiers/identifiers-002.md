# Khai báo @Id và các yêu cầu về tính ổn định của định danh

## Mục tiêu

Mỗi JPA entity đại diện cho một thực thể có danh tính riêng trong bảng cơ sở dữ liệu và trong Persistence Context. Để JPA provider (như Hibernate) và Spring Data JPA quản lý đúng vòng đời, cache cấp một và các quan hệ khóa ngoại, thuộc tính định danh phải được khai báo đúng chuẩn `@Id` và duy trì ổn định trong suốt vòng đời thực thể.

Sau bài học này, bạn có thể:

- Hiểu vai trò bắt buộc của `@Id` (`jakarta.persistence.Id`) trong Jakarta Persistence 3.1 và Identity Map của Persistence Context.
- Chọn kiểu Java phù hợp cho `@Id` và phân biệt ảnh hưởng của vị trí đặt `@Id` (`FIELD` access vs `PROPERTY` access).
- Khai báo ánh xạ tên cột/bảng tường minh (`@Column`, `@Table`) để tránh lệch schema với `PhysicalNamingStrategy`.
- Thiết kế định danh ổn định: bất biến giá trị sau khi persist, giữ vững `equals()`/`hashCode()` từ `Transient` đến `Managed`/`Detached` và an toàn với `HibernateProxy`.
- Viết kiểm thử `@DataJpaTest` xác minh metamodel `@Id`, Identity Map, `HashSet` và so sánh với proxy.

Ví dụ trong bài sử dụng Java 17+, Spring Boot 3.x, Spring Data JPA 3.x, Jakarta Persistence 3.1 (`jakarta.persistence.*`) và Hibernate 6.x.

## 1. Vai trò của `@Id` trong JPA và Persistence Context

Theo đặc tả Jakarta Persistence, mọi lớp được đánh dấu `@Entity` **bắt buộc** phải có định danh (thường là `@Id`, hoặc `@EmbeddedId` / `@IdClass` cho khóa ghép). Nếu thiếu `@Id`, quá trình khởi tạo `EntityManagerFactory` sẽ thất bại ngay lúc ứng dụng khởi động (Hibernate ném `AnnotationException: Entity '...' has no identifier`).

Lỗi thiếu `@Id` thường không bị phát hiện nếu dự án chỉ chạy unit test với Mockito vì mock không nạp Hibernate metamodel; do đó luôn cần ít nhất một bài test `@DataJpaTest` để kiểm chứng ánh xạ JPA.

Trong hệ thống, `@Id` phục vụ hai mục đích cốt lõi:

1. **Khóa chính ở cơ sở dữ liệu (Primary Key):** phân biệt duy nhất từng dòng dữ liệu và làm đích tham chiếu cho các khóa ngoại (`FOREIGN KEY`).
2. **Khóa trong Identity Map (First-Level Cache):** Hibernate quản lý mọi entity đang `managed` theo cặp `(EntityClass, Id)`. Trong cùng một Persistence Context (thường gắn với một `@Transactional`), hai lần gọi `findById(10L)` hoặc truy vấn trả về cùng bản ghi sẽ trả về **cùng một tham chiếu instance Java**, bảo đảm thay đổi trên bộ nhớ nhất quán trước khi flush.

Cần phân biệt rõ:

- **`@Id`**: bắt buộc, chỉ định thuộc tính nào là khóa chính của entity.
- **`@GeneratedValue`**: tùy chọn, chỉ định chiến lược tự sinh giá trị cho `@Id` (`IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, `AUTO`). Nếu ứng dụng tự gán khóa (hoặc dùng natural key), entity vẫn bắt buộc có `@Id` dù không có `@GeneratedValue`.

## 2. Khai báo `@Id`, kiểu dữ liệu và chiến lược truy cập

### 2.1. Các kiểu Java hợp lệ cho `@Id`

Đặc tả Jakarta Persistence hỗ trợ các kiểu sau cho khóa chính đơn:

| Nhóm kiểu | Ví dụ | Lưu ý thiết kế |
|---|---|---|
| Số nguyên dạng wrapper | `Long`, `Integer`, `BigInteger` | **Khuyến nghị `Long`** cho khóa thay thế; giá trị `null` thể hiện rõ entity chưa được cấp ID. |
| Số nguyên primitive | `long`, `int` | Hạn chế dùng nếu ID tự sinh, vì giá trị mặc định `0` không phân biệt được trạng thái `null` khi kiểm tra `isNew()`. |
| Chuỗi | `String` | Phù hợp cho mã tự nhiên ngắn, bất biến (như mã ISO 2 ký tự); cần chuẩn hóa chữ hoa/thường và khoảng trắng nhất quán. |
| Định danh 128-bit | `java.util.UUID` | Hỗ trợ chuẩn với `GenerationType.UUID` từ Jakarta Persistence 3.1 / Hibernate 6 hoặc gán từ ứng dụng. |
| Số thập phân / Thời gian | `BigDecimal`, `java.util.Date`, `java.sql.Date` | **Tránh dùng** làm `@Id` vì `BigDecimal.equals()` phụ thuộc `scale` (`1.0` != `1.00`), còn ngày giờ dễ lệch độ chính xác giữa JVM và DB. |

### 2.2. Field access vs Property access

Vị trí đặt `@Id` quyết định chiến lược truy cập mặc định của JPA trên entity đó:

- **Field access (phổ biến nhất):** Đặt `@Id` trực tiếp trên field. JPA provider đọc/ghi trực tiếp thông qua reflection vào các field, và mọi annotation mapping khác (`@Column`, `@ManyToOne`, `@Version`) cũng phải đặt trên field. Cách này giúp đóng gói setter và giữ logic kiểm tra bất biến ở constructor/method nghiệp vụ mà không bị JPA kích hoạt nhầm.
- **Property access:** Đặt `@Id` trên phương thức getter (`getId()`). JPA provider gọi cặp getter/setter để đọc/ghi trạng thái. Nếu đặt `@Id` trên field nhưng lại gắn `@Column` trên getter, JPA provider sẽ bỏ qua annotation đặt sai vị trí.

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "invoice_seq_gen")
    @SequenceGenerator(name = "invoice_seq_gen", sequenceName = "invoice_seq", allocationSize = 50)
    @Column(name = "invoice_id", nullable = false, updatable = false)
    private Long id;

    @Column(name = "invoice_code", nullable = false, updatable = false, length = 40)
    private String invoiceCode;

    protected Invoice() {
        // Bắt buộc theo chuẩn JPA để provider và Hibernate proxy khởi tạo instance.
    }

    public Invoice(String invoiceCode) {
        if (invoiceCode == null || invoiceCode.isBlank()) {
            throw new IllegalArgumentException("invoiceCode must not be blank");
        }
        this.invoiceCode = invoiceCode.strip();
    }

    public Long getId() {
        return id;
    }

    public String getInvoiceCode() {
        return invoiceCode;
    }
}
```

### 2.3. Yêu cầu của `@Entity` đối với proxy và ánh xạ tên cột

1. **Constructor không tham số `protected` hoặc `public`:** Hibernate dùng reflection tạo instance khi đọc dữ liệu và tạo subclass proxy động (`HibernateProxy`) cho quan hệ `LAZY` hoặc `getReferenceById(id)`.
2. **Không khai báo lớp entity hoặc method persistent là `final`:** Nếu lớp `Invoice` là `final`, Hibernate không thể tạo proxy subclass dẫn tới mất khả năng lazy loading cho các tham chiếu `@ManyToOne(fetch = FetchType.LAZY)` hoặc `getReferenceById()`.
3. **Khai báo `@Table(name = ...)` và `@Column(name = ...)` tường minh:** Khi thiếu `@Column(name = ...)`, Hibernate dịch tên thuộc tính Java thông qua `ImplicitNamingStrategy` và `PhysicalNamingStrategy` (ví dụ `CamelCaseToUnderscoresNamingStrategy`). Nếu bảng production dùng tên cột cố định như `invoice_id` trong khi field Java tên là `id`, việc bỏ sót `@Column(name = "invoice_id")` hoặc đổi naming strategy khi nâng cấp phiên bản sẽ gây lỗi SQL khi truy vấn. Bật `spring.jpa.hibernate.ddl-auto=validate` trong CI giúp phát hiện sai lệch tên bảng/cột ngay lúc khởi động.

## 3. Các yêu cầu về tính ổn định của định danh

Tính ổn định của định danh là nguyên tắc cốt lõi để Persistence Context, các collection Java (`Set`, `Map`), khóa ngoại và cache hoạt động chính xác.

### 3.1. Giá trị `@Id` phải bất biến sau khi persist

Một khi entity đã được đưa vào Persistence Context hoặc đã tồn tại trong cơ sở dữ liệu, giá trị `@Id` **không được phép thay đổi**:

- Hibernate sử dụng `@Id` làm khóa tra cứu trong Identity Map. Nếu bạn sửa giá trị `@Id` của một managed entity, khi `flush()` Hibernate có thể ném lỗi `HibernateException: identifier of an instance of ... was altered from X to Y`.
- Về mặt cấu trúc dữ liệu, đổi khóa chính kéo theo phải cập nhật toàn bộ khóa ngoại ở các bảng con, vô hiệu hóa cache cấp hai, và làm sai lệch tham chiếu trong log hoặc sự kiện đã phát ra.

Thực hành khuyến nghị:

- Không tạo `public void setId(...)` cho các entity dùng khóa thay thế.
- Đặt `updatable = false` trên `@Column` của trường định danh (và các khóa tự nhiên bất biến) để ngăn Hibernate đưa cột khóa vào câu lệnh `UPDATE` thông thường. Lưu ý đây là cờ ở tầng ORM, không thay thế ràng buộc hay phân quyền ở database.
- Nếu thuộc tính nghiệp vụ (như email, số điện thoại, thậm chí mã hiển thị) có thể thay đổi theo yêu cầu sản phẩm, hãy giữ nó làm cột thường (có `UNIQUE` constraint nếu cần) và dùng một surrogate `@Id` bất biến làm khóa chính.

### 3.2. Ổn định `equals()` và `hashCode()` qua mọi trạng thái vòng đời

Trong vòng đời JPA, một entity có thể chuyển từ `Transient` (mới tạo bằng `new`, `@Id` tự sinh còn `null`) sang `Managed` (sau `persist()`/`flush()`, `@Id` đã có giá trị khác `null`), rồi `Detached` (sau khi transaction kết thúc).

Hai sai lầm phổ biến nhất khi viết `equals()` và `hashCode()` cho entity dùng `@Id` sinh tự động:

1. **Dùng `Objects.equals(id, other.id)` mà không kiểm tra `id != null`:**
   Khi hai entity mới tạo chưa persist (cùng có `id == null`), `Objects.equals(null, null)` trả về `true`. Nếu bạn thêm cả hai entity con mới vào một `Set<OrderItem>` trước khi `save()`, phần tử thứ hai bị coi là trùng phần tử thứ nhất và bị `HashSet` loại bỏ âm thầm.
2. **Tính `hashCode()` từ trường `@Id` sinh tự động:**
   Khi entity ở trạng thái `Transient`, `id` là `null` nên `hashCode()` ra `0`. Sau khi `persist()` hoặc `flush()`, database cấp `id = 42`, làm `hashCode()` đổi sang giá trị mới. Nếu entity đang nằm trong `HashSet` hoặc làm key trong `HashMap`, phần tử bị kẹt ở bucket cũ khiến `set.contains(entity)` hoặc `set.remove(entity)` trả về `false`.

### 3.3. Tương thích với `HibernateProxy`

Khi tải quan hệ `FetchType.LAZY` hoặc gọi `repository.getReferenceById(id)`, Hibernate trả về một đối tượng proxy động (subclass của entity, ví dụ `Invoice$HibernateProxy$...`) thay vì instance lớp `Invoice` thuần.

Nếu triển khai `equals()` theo kiểu IDE truyền thống:

- `if (this.getClass() != o.getClass()) return false;` → **Sai**, vì `Invoice.class != Invoice$HibernateProxy.class`, khiến so sánh giữa entity đã tải thật và proxy cùng ID trả về `false`.
- Truy cập trực tiếp field `other.id` trong `equals()` → **Sai với proxy chưa khởi tạo**, vì các field trên subclass proxy mang giá trị mặc định `null`; chỉ khi gọi getter `other.getId()` thì proxy interceptor mới trả về đúng ID (mà không cần query thêm toàn bộ các cột khác).

Cách triển khai `equals()` và `hashCode()` an toàn cho entity dùng surrogate `@Id` tự sinh:

```java
import java.util.Objects;
import org.hibernate.proxy.HibernateProxy;

@Override
public final boolean equals(Object o) {
    if (this == o) {
        return true;
    }
    if (o == null) {
        return false;
    }
    Class<?> oEffectiveClass = o instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : o.getClass();
    Class<?> thisEffectiveClass = this instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass()
            : this.getClass();
    if (thisEffectiveClass != oEffectiveClass) {
        return false;
    }
    Invoice other = (Invoice) o;
    return getId() != null && Objects.equals(getId(), other.getId());
}

@Override
public final int hashCode() {
    return this instanceof HibernateProxy proxy
            ? proxy.getHibernateLazyInitializer().getPersistentClass().hashCode()
            : getClass().hashCode();
}
```

Đánh đổi của mẫu này:

- `hashCode()` trả về hằng số cố định theo effective class nên bất biến hoàn toàn từ `Transient` → `Managed` → `Detached`, không bao giờ làm lạc phần tử trong `HashSet`.
- Dù các instance cùng loại nằm chung một hash bucket, trong thực tế một collection aggregate thường có kích thước vừa phải nên chi phí tra cứu `equals()` theo `id` là rất nhỏ so với lỗi mất phần tử.
- Nếu entity có **khóa tự nhiên hoặc UUID gán sẵn ngay trong constructor** (bất biến và khác `null` ngay từ khi `Transient`), bạn có thể dựa vào khóa bất biến đó cho cả `equals()` và `hashCode()`, vẫn giữ phép kiểm tra effective class và gọi getter thay vì đọc trực tiếp field.
- **Tránh dùng `@Data` hoặc `@EqualsAndHashCode` mặc định của Lombok trên `@Entity`:** Chúng đưa mọi field (kể cả `@Id` mutable khi persist, `@Version` và các collection `LAZY`) vào `equals()`/`hashCode()`/`toString()`, dễ gây đổi hash code, `LazyInitializationException` hoặc `StackOverflowError` ở quan hệ hai chiều.

### 3.4. Phân biệt tính ổn định định danh với tính liên tục và bảo mật

- **Ổn định (stable) không đồng nghĩa không có khoảng trống (gapless):** Khi transaction rollback hoặc sequence cấp trước theo lô, các số ID có thể bị bỏ qua. Không dùng `@Id` kỹ thuật làm số chứng từ kế toán liên tiếp không khe hở.
- **Định danh không phải cơ chế phân quyền:** Dù dùng `Long` hay `UUID`, luôn kiểm tra quyền sở hữu tài nguyên (ví dụ `tenantId` hoặc `ownerId`) ở tầng nghiệp vụ/truy vấn thay vì dựa vào việc đoán khó hay dễ giá trị `@Id`.

## 4. Ví dụ hoàn chỉnh với Spring Data JPA và kiểm thử `@DataJpaTest`

### 4.1. Repository

`InvoiceRepository.java`:

```java
package com.example.catalog;

import org.springframework.data.jpa.repository.JpaRepository;

public interface InvoiceRepository extends JpaRepository<Invoice, Long> {
}
```

### 4.2. Cập nhật `Invoice` với `equals()` và `hashCode()` an toàn proxy

Đặt phương thức `equals()` và `hashCode()` chuẩn effective class + `getId()` vào lớp `Invoice` ở mục 2.2 (giữ `final` cho hai phương thức này là hợp lệ vì logic dựa trên effective class không cần proxy ghi đè thêm, còn các getter/business method khác vẫn để non-final để Hibernate tạo proxy).

### 4.3. Kiểm thử bằng `@DataJpaTest`

`InvoiceIdentityStabilityTest.java`:

```java
package com.example.catalog;

import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManagerFactory;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class InvoiceIdentityStabilityTest {

    @Autowired
    private InvoiceRepository repository;

    @Autowired
    private TestEntityManager em;

    @Autowired
    private EntityManagerFactory emf;

    @Test
    void metamodelRegistersIdAndIdentityMapReturnsSameManagedInstance() {
        var entityType = emf.getMetamodel().entity(Invoice.class);
        assertThat(entityType.getId(Long.class).getName()).isEqualTo("id");

        Invoice saved = repository.saveAndFlush(new Invoice("INV-2026-001"));

        Invoice firstRead = repository.findById(saved.getId()).orElseThrow();
        Invoice secondRead = repository.findById(saved.getId()).orElseThrow();

        assertThat(firstRead).isSameAs(secondRead);
    }

    @Test
    void transientEntitiesAreDistinctAndSurviveHashSetAcrossPersist() {
        Invoice first = new Invoice("INV-2026-002");
        Invoice second = new Invoice("INV-2026-003");

        Set<Invoice> set = new HashSet<>();
        set.add(first);
        set.add(second);
        assertThat(set).hasSize(2);

        repository.saveAllAndFlush(set);

        assertThat(set).contains(first, second);

        em.clear();
        Invoice proxyRef = repository.getReferenceById(first.getId());
        assertThat(first).isEqualTo(proxyRef);
        assertThat(proxyRef).isEqualTo(first);
    }
}
```

Bài test kiểm chứng ba hành vi trọng yếu:

1. Metamodel xác nhận `@Id` hợp lệ trên `Invoice` và Identity Map trả về cùng một instance trong cùng Persistence Context.
2. Hai entity `Transient` khác nhau không bị coi là bằng nhau khi thêm vào `HashSet`, và vẫn tìm thấy trong `HashSet` sau khi `saveAllAndFlush` cấp ID.
3. Sau khi `em.clear()`, entity `Detached` (`first`) và `HibernateProxy` trả về từ `getReferenceById()` đối xứng bằng nhau qua `equals()`.

## 5. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Lỗi `AnnotationException: Entity has no identifier` khi boot | Lớp `@Entity` thiếu `@Id` (hoặc `@EmbeddedId`) | Bổ sung `@Id` và thêm `@DataJpaTest` vào CI để phát hiện sớm |
| Đọc sai tên cột ID sau nâng cấp naming strategy | Thiếu `@Column(name = "...")` trên `@Id` khi bảng dùng tên riêng (như `order_id`) | Khai báo tường minh `@Table` và `@Column(name = "...")`, bật `ddl-auto=validate` |
| `HibernateException: identifier ... was altered` | Code thay đổi giá trị `@Id` của entity đã persist | Không cung cấp `setId()`, giữ `updatable = false` trên cột định danh |
| Hai entity mới bị gộp thành 1 trong `HashSet` | `equals()` viết `Objects.equals(id, other.id)` thiếu kiểm tra `id != null` | Chỉ so bằng ID khi `getId() != null` |
| Entity biến mất khỏi `HashSet`/`HashMap` sau `save()` | `hashCode()` phụ thuộc `@Id` tự sinh thay đổi từ `null` sang số | Dùng `hashCode()` bất biến theo effective class hoặc khóa tự nhiên bất biến |
| `equals()` trả `false` khi so entity thật với `LAZY` proxy | Dùng `getClass() != o.getClass()` hoặc đọc field `other.id` trực tiếp | Dùng effective class của `HibernateProxy` và gọi `other.getId()` |
| Dùng `@Data` của Lombok trên `@Entity` gây lỗi `LazyInitializationException` hoặc vỡ `Set` | `@Data` sinh `equals`/`hashCode`/`toString` trên mọi field và collection | Thay bằng `@Getter`, `@NoArgsConstructor(access = PROTECTED)` và `equals`/`hashCode` chuẩn JPA |

## Checklist trước khi merge

- [ ] Mọi `@Entity` đều có `@Id` (hoặc khóa ghép) và được kiểm tra khởi tạo bằng `@DataJpaTest`.
- [ ] Tên bảng và tên cột `@Id` được khai báo tường minh nếu khác quy ước mặc định, khớp schema migration (`ddl-auto=validate`).
- [ ] Vị trí đặt `@Id` nhất quán với toàn bộ annotation mapping khác (`FIELD` hoặc `PROPERTY` access).
- [ ] Lớp `@Entity` có constructor không tham số `protected`/`public` và không khai báo `final`.
- [ ] Giá trị `@Id` bất biến sau khi persist; không mở `setId()` công khai cho surrogate key.
- [ ] `equals()` và `hashCode()` an toàn với trạng thái `Transient`, `Managed`, `Detached` và `HibernateProxy`.
- [ ] Không dùng Lombok `@Data` hay `@EqualsAndHashCode` mặc định trên `@Entity`.

## Kết luận

`@Id` không chỉ là khóa chính trong cơ sở dữ liệu mà còn là neo định danh cho Identity Map của Persistence Context. Để hệ thống ổn định khi mở rộng, hãy khai báo `@Id` và tên cột tường minh, bảo đảm giá trị định danh bất biến sau khi persist, và cài đặt `equals()`/`hashCode()` nhất quán qua mọi trạng thái vòng đời cũng như `HibernateProxy`.
