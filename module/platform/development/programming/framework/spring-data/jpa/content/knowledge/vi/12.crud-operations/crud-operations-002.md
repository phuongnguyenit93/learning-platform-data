# Nhận diện Entity mới qua thuộc tính version, id và Persistable

`repository.save(entity)` không chỉ đơn giản thực hiện “INSERT nếu chưa có, UPDATE nếu đã có”. Trước hết, Spring Data JPA cần quyết định instance được xem là mới hay không để chọn lời gọi JPA phù hợp: `persist` hoặc `merge`.

Quyết định đó thường dựa trên metadata và state trong đối tượng Java, không phải một truy vấn kiểm tra tồn tại được thực hiện tự động cho mọi lần save. Với khóa gán trước, UUID được tạo sớm hoặc version được khởi tạo sai, nhánh được chọn có thể khác ý định của người viết nghiệp vụ.

Bài học giải thích thứ tự nhận diện, cách dùng `Persistable` và những giới hạn liên quan tới lifecycle, transaction, rollback và kiểm thử. Ví dụ dùng Jakarta Persistence cùng cơ chế nhận diện chuẩn của Spring Data JPA.

## 1. isNew quyết định API, không quyết định trực tiếp một câu SQL

Có thể hình dung hành vi của `save`:

```text
Entity được xem là mới?
  ├─ Có    → EntityManager.persist(entity)
  └─ Không → EntityManager.merge(entity)
```

Đây là mô hình giải thích, không phải lời khẳng định một `save` luôn chạy SQL ngay tại dòng đó.

`persist` làm entity mới trở thành managed và được lên lịch ghi theo lifecycle. `merge` sao chép trạng thái mới/detached vào một managed instance phù hợp; nó không đồng nghĩa chắc chắn chỉ chạy UPDATE. INSERT/UPDATE thực tế còn do provider, mapping và trạng thái persistence quyết định. [API EntityManager](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html)

Không xem `save` hoặc `merge` là một upsert nguyên tử tương đương câu SQL đặc thù database. Chúng có ngữ nghĩa entity và persistence context, cùng các điều kiện version/cascade tương ứng.

## 2. Thứ tự nhận diện trong Spring Data JPA

Với cấu hình repository chuẩn, có thể dùng cây quyết định sau:

```mermaid
flowchart TD
    A[Entity được truyền vào save] --> B{Implement Persistable?}
    B -->|Có| C[Dùng entity.isNew]
    B -->|Không| D{Có Version kiểu không primitive?}
    D -->|Có| E{Version có null?}
    E -->|Có| F[Xem là mới]
    E -->|Không| G[Xem là không mới]
    D -->|Không| H{ID có null?}
    H -->|Có| F
    H -->|Không| G
```

Sơ đồ tập trung vào ID dạng object như `Long`, `String`, `UUID`. Với kiểu ID primitive hoặc mapping đặc thù, cần đối chiếu metadata và phiên bản đang dùng; chọn wrapper thường giúp biểu diễn trạng thái chưa có ID rõ ràng hơn.

Điểm quan trọng:

- `Persistable` cung cấp cách nhận diện riêng qua `isNew()`.
- Mặc định JPA module ưu tiên version **không phải primitive**.
- Chỉ khi không có version thích hợp, nó mới dùng ID để suy luận.
- Việc này không kiểm chứng hàng tương ứng có tồn tại trong database hay không.

Cơ chế và ngoại lệ của primitive version được mô tả trong tài liệu Spring Data JPA. [Persisting entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

## 3. ID null: trường hợp đơn giản của khóa được sinh

Ví dụ:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Nếu entity không có version dạng wrapper và chưa có ID:

```text
id = null → được xem là mới → persist
```

Sau khi được provider cấp khóa, ID không còn null. Một instance được load lại hoặc detached với ID đã có thường được xem là không mới theo nhánh ID.

Không chủ động gán một giá trị bất kỳ vào field ID có `@GeneratedValue` để điều khiển nhánh save. Khóa do provider quản lý phải được sử dụng theo hợp đồng generator; sự kết hợp “generated ID nhưng ứng dụng tự gán trước” có thể tạo trạng thái không hợp lệ.

`id != null` cũng không chứng minh đã commit. Generator có thể cấp ID trước khi INSERT, hoặc INSERT đã xảy ra nhưng transaction sau đó rollback.

## 4. Version dạng wrapper được xét trước ID

Ví dụ với khóa do ứng dụng gán:

```java
@Id
@Column(name = "customer_id", length = 40)
private String id;

@Version
private Long version;
```

Một instance mới có thể có:

```text
id = "C-001"
version = null
```

Dù ID đã có giá trị, version wrapper null khiến Spring Data JPA xem entity là mới. Điều này hữu ích cho entity có assigned ID và thực sự dùng optimistic locking.

Sau khi provider xử lý persistence, version được khởi tạo theo cơ chế tương ứng. Một version không null, kể cả `0L`, là dấu hiệu “không mới” trong nhánh nhận diện này.

Không tự khởi tạo:

```java
@Version
private Long version = 0L;
```

rồi kỳ vọng entity mới vẫn được nhận diện theo `id == null`. Khi version wrapper có mặt, giá trị không null đã quyết định nhánh trước khi xét ID.

Cũng không đặt version của một entity cũ về null để “ép insert” hoặc để làm mất lỗi optimistic locking. Version thuộc cơ chế kiểm soát đồng thời; sửa nó tùy ý làm sai cả state detection lẫn bảo vệ cập nhật.

## 5. Primitive version không có cùng ý nghĩa

So sánh:

```java
@Version
private Long version;  // Có thể null.
```

với:

```java
@Version
private long version;  // Luôn có một giá trị, mặc định là 0.
```

Trong JPA, giá trị version đầu tiên của một entity đã được ghi có thể là zero. Vì vậy primitive `long version == 0` không đủ phân biệt mới với đã lưu. Spring Data JPA không dùng primitive version theo cách “zero nghĩa là mới”; nó quay về nhận diện theo ID.

Đừng áp dụng bảng quy tắc của một Spring Data module khác hoặc quy tắc tổng quát của Commons mà bỏ qua sự khác biệt riêng của JPA.

Ma trận với ID dạng object, không implement `Persistable`:

| Mapping/state | ID | Version | Nhánh nhận diện | API được chọn |
|---|---|---|---|---|
| Không có version | null | — | Mới theo ID | persist |
| Không có version | Có giá trị | — | Không mới theo ID | merge |
| `Long @Version` | null | null | Mới theo version | persist |
| `Long @Version` | Có giá trị | null | Mới theo version | persist |
| `Long @Version` | Có giá trị | `0L` | Không mới theo version | merge |
| `Long @Version` | null | `0L` | Không mới theo version | merge, dù state có thể không hợp lệ với mapping |
| `long @Version` | null | `0` | Mới theo ID | persist |
| `long @Version` | Có giá trị | `0` | Không mới theo ID | merge |

Bảng mô tả lựa chọn API ở Spring Data JPA, không bảo đảm provider sẽ chấp nhận mọi tổ hợp dữ liệu đó.

## 6. Ví dụ assigned ID với version thật

```java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "assigned_customer")
public class AssignedCustomer {
    @Id
    @Column(name = "customer_id", nullable = false, length = 40)
    private String id;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    protected AssignedCustomer() {
    }

    public AssignedCustomer(String id, String displayName) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = id;
        rename(displayName);
    }

    public void rename(String displayName) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface AssignedCustomerRepository
        extends JpaRepository<AssignedCustomer, String> {
}
```

Một instance tạo bằng constructor có ID nhưng version null. Khi lưu mới, provider quản lý việc khởi tạo version; không cần setter để client gán version trong ví dụ này.

`@Column(nullable=false)` cho version mô tả cột DB, trong khi version Java có thể null ở instance chưa được persist. Hai điều này không mâu thuẫn: provider cần điền giá trị thích hợp trước khi ghi hàng hợp lệ.

Chỉ thêm `@Version` khi entity thật sự cần optimistic locking và schema hỗ trợ nó. Không coi version như một cờ tùy tiện chỉ để giảm SELECT trong một tác vụ nhập.

## 7. Khóa gán trước nhưng không có version

Các trường hợp thường gặp:

- ID là mã do hệ thống nguồn cung cấp.
- UUID được ứng dụng tạo trước.
- Khóa nghiệp vụ đã biết khi tạo entity.
- Một số composite ID được xây trước khi lưu.

Nếu không có version wrapper và ID đã không null, nhánh mặc định thường là `merge`, dù mã nghiệp vụ biết instance này chưa từng được lưu.

Điều này có thể dẫn tới thêm công việc kiểm tra/copy/load theo provider. Không khẳng định mọi merge luôn thực hiện đúng một SELECT rồi một INSERT; SQL thực tế phụ thuộc mapping, provider, cache và phiên bản.

Đặc biệt, một ID gán trước trùng hàng có sẵn không nên được xem là “hãy tự cập nhật” nếu API nghiệp vụ đang là tạo mới. Lựa chọn tạo mới, cập nhật hoặc upsert phải được định nghĩa rõ thay vì vô tình phụ thuộc state detection.

## 8. Persistable: entity tự cung cấp câu trả lời isNew

`Persistable<ID>` phù hợp khi cần quản lý nhận diện mới cho entity như assigned-ID không có version. Spring Data JPA dùng kết quả `isNew()` thay cho suy luận mặc định.

Ví dụ:

```java
package com.example.customer;

import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.PostLoad;
import jakarta.persistence.PostPersist;
import jakarta.persistence.Table;
import jakarta.persistence.Transient;
import org.springframework.data.domain.Persistable;

@Entity
@Table(name = "imported_customer")
public class ImportedCustomer implements Persistable<UUID> {
    @Id
    @Column(name = "customer_id", nullable = false)
    private UUID id;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Transient
    private boolean newEntity = true;

    protected ImportedCustomer() {
    }

    public ImportedCustomer(UUID id, String displayName) {
        if (id == null) {
            throw new IllegalArgumentException("id is required");
        }
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("displayName must not be blank");
        }
        this.id = id;
        this.displayName = displayName;
    }

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public String getDisplayName() {
        return displayName;
    }

    @PostPersist
    @PostLoad
    void markNotNew() {
        this.newEntity = false;
    }
}
```

Ở đây:

- Mới tạo bằng constructor: `isNew()` trả true dù UUID đã có.
- Sau callback `@PostPersist`: cờ chuyển false.
- Entity được load: `@PostLoad` chuyển cờ false.
- Cờ có `jakarta.persistence.Transient`, nên không trở thành cột DB.

Mẫu cờ transient kết hợp callback được Spring Data JPA giới thiệu cho assigned identifiers. [Persistable và lifecycle callbacks](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

Entity dùng field access trong ví dụ. Nếu dự án dùng property access, bảo đảm các property hỗ trợ như `isNew` không bị map ngoài ý định.

## 9. isNew là trách nhiệm thật sự của ứng dụng

Một implementation sai có thể là:

```java
@Override
public boolean isNew() {
    return true;
}
```

Nó làm cả entity đã tồn tại bị đưa vào nhánh persist. Khi đó provider có thể báo detached entity, duplicate identity hoặc lỗi constraint tại persist/flush/commit.

Chiều ngược lại, luôn trả false đẩy mọi entity vào merge và không đạt mục tiêu phân biệt tạo mới.

Không để client HTTP quyết định trực tiếp một cờ `newEntity` để điều khiển thao tác persistence. Dùng DTO và quy trình nghiệp vụ rõ ràng; cờ là trạng thái hỗ trợ nội bộ, không phải một quyền lựa chọn INSERT/UPDATE từ bên ngoài.

Cũng không gọi `repository.existsById(id)` bên trong `isNew()` cho từng lần save như một cách mặc định. Điều đó có thể tạo truy vấn lặp theo từng dòng, làm vòng phụ thuộc khó kiểm soát và vẫn có race giữa kiểm tra với ghi.

Nếu nhiều giao dịch cùng tạo một ID, primary key/unique constraint và chính sách lỗi của database vẫn cần bảo vệ tính duy nhất. isNew không thay thế chúng.

## 10. PostPersist không có nghĩa transaction đã commit

Callback được gọi theo lifecycle persistence, không phải một thông báo commit thành công. `save()` có thể chưa làm callback chạy ngay nếu thao tác còn chờ flush; với chiến lược khác, INSERT/callback có thể xảy ra sớm.

Sau một `flush` thành công, có thể đã có:

```text
ID được cấp hoặc đã dùng
version được khởi tạo
newEntity chuyển false
```

Nhưng transaction vẫn có thể rollback sau đó. DB không giữ hàng, trong khi đối tượng Java không tự quay về nguyên trạng trước giao dịch.

Jakarta Persistence lưu ý state của entity, version và generated values sau rollback có thể không nhất quán cho việc tái sử dụng. [Entity lifecycle và rollback](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Vì vậy khi retry một thao tác tạo mới đã rollback:

- Dùng transaction/persistence context mới.
- Xây lại command/entity theo trạng thái nghiệp vụ đã xác định.
- Đánh giá hàng có thể đã commit ở một lần gọi khác hoặc kết quả commit chưa rõ.
- Áp dụng idempotency/unique key phù hợp.

Không chỉ đặt cờ lại true hoặc version về null trên một object còn lại rồi coi như mọi trường hợp đã được giải quyết.

## 11. Phân biệt isNew với trạng thái managed/detached

| Câu hỏi | Công cụ/khái niệm phù hợp |
|---|---|
| Spring Data sẽ chọn persist hay merge? | EntityInformation/isNew |
| Instance đang thuộc persistence context hiện tại không? | `EntityManager.contains(entity)` |
| Hàng có đang tồn tại ở DB theo một query không? | Query theo ID/business key |
| Transaction đã commit chưa? | Ranh giới giao dịch và kết quả commit |

Một entity có ID không null và `isNew=false` vẫn có thể đang managed hoặc detached. Hai trạng thái đó không được phân biệt chỉ bằng cờ mới/cũ.

Một entity managed đã được load có thể được sửa và dirty checking trong transaction mà không cần gọi save lần nữa. Việc chọn merge trong một lời gọi thừa không biến nó thành một đối tượng “cũ” theo ý nghĩa nghiệp vụ khác.

Ngược lại, một instance Java được tạo bằng `new` để đại diện một hàng cũ không tự trở thành một managed update chỉ vì nó có cùng ID.

## 12. Dùng kết quả save đúng cách khi có merge

Với detached entity, `merge` trả về managed instance nhận trạng thái; đối tượng đầu vào không tự trở thành chính instance đó.

Trong một transaction đang hoạt động:

```java
AssignedCustomer managed = repository.save(detachedCustomer);
managed.rename("Tên mới");
```

Không bỏ qua kết quả rồi chỉ sửa `detachedCustomer` tiếp nếu đang mong dirty checking theo dõi những thay đổi sau merge.

Nhưng phạm vi transaction vẫn quan trọng. Nếu chỉ có transaction của repository method và nó đã kết thúc khi save trả về, biến đặt tên `managed` không bảo đảm đối tượng còn managed ở các dòng ngoài transaction.

Một luồng cập nhật thường rõ ràng hơn:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final AssignedCustomerRepository repository;

    public CustomerService(AssignedCustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void rename(String id, String newName) {
        AssignedCustomer customer = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("customer not found"));
        customer.rename(newName);
    }
}
```

Entity được load và sửa trong cùng transaction. Ví dụ không cần reset version, không tạo một object mới rồi đoán `isNew`, cũng không cần một save bắt buộc cho dirty checking.

Nếu API cần bảo vệ cả cập nhật từ client đã đọc dữ liệu cũ, thiết kế hợp đồng expected version theo yêu cầu. Tự load bản mới nhất rồi sửa không tự giải quyết mọi tình huống stale command từ người dùng.

## 13. Kiểm tra quyết định nhận diện trong context thật

Khi chẩn đoán, có thể hỏi metadata mà Spring Data JPA dùng:

```java
import org.springframework.data.jpa.repository.support.JpaEntityInformation;
import org.springframework.data.jpa.repository.support.JpaEntityInformationSupport;

JpaEntityInformation<AssignedCustomer, ?> information =
        JpaEntityInformationSupport.getEntityInformation(
                AssignedCustomer.class, entityManager);

boolean newBeforeSave = information.isNew(customer);
```

Đoạn này cần `EntityManager` và entity thật trong context của test/chẩn đoán. Nó hữu ích để xác nhận metadata đang có hiệu lực, đặc biệt khi có `@MappedSuperclass`, access strategy hoặc version được kế thừa.

Không biến việc gọi API support này thành một lớp logic nghiệp vụ song song với repository. Mục tiêu là hiểu và kiểm chứng quyết định, không tự phát minh một cơ chế chọn SQL khác.

## 14. Kiểm thử assigned ID có version

Ví dụ sử dụng entity/repository ở trên:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.jpa.repository.support.JpaEntityInformationSupport;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class AssignedCustomerStateTest {
    @Autowired
    AssignedCustomerRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void assignedIdWithNullVersionIsRecognizedAsNew() {
        AssignedCustomer customer = new AssignedCustomer("C-001", "Lan");
        var information = JpaEntityInformationSupport.getEntityInformation(
                AssignedCustomer.class, entityManager);

        assertThat(customer.getId()).isNotNull();
        assertThat(customer.getVersion()).isNull();
        assertThat(information.isNew(customer)).isTrue();

        AssignedCustomer saved = repository.saveAndFlush(customer);
        assertThat(saved.getVersion()).isNotNull();
        assertThat(information.isNew(saved)).isFalse();

        entityManager.clear();
        AssignedCustomer loaded = repository.findById("C-001").orElseThrow();
        assertThat(loaded.getDisplayName()).isEqualTo("Lan");
        assertThat(information.isNew(loaded)).isFalse();
    }

    @Test
    void mergeReturnsManagedCopyForDetachedInstance() {
        AssignedCustomer original = repository.saveAndFlush(
                new AssignedCustomer("C-002", "Bình"));
        entityManager.clear();

        original.rename("Bình mới");
        AssignedCustomer saved = repository.save(original);

        assertThat(saved).isNotSameAs(original);
        assertThat(entityManager.contains(saved)).isTrue();
        assertThat(entityManager.contains(original)).isFalse();

        entityManager.flush();
        entityManager.clear();
        assertThat(repository.findById("C-002").orElseThrow().getDisplayName())
                .isEqualTo("Bình mới");
    }
}
```

Test mặc định của `@DataJpaTest` có transaction bao quanh để kiểm tra trạng thái managed tại các điểm trên. Nó không chứng minh dữ liệu đã commit cho một client khác. Nếu mục tiêu là kiểm tra commit/rollback giữa transaction, thiết kế một test có ranh giới phù hợp thay vì suy ra từ flush.

Đừng assert cứng rằng version đầu tiên phải là một số cụ thể nếu hợp đồng cần kiểm tra chỉ là null trước persistence và được quản lý sau đó.

## 15. Ma trận cần kiểm thử cho Persistable

Với `ImportedCustomer`, nên bao phủ:

| Trạng thái | Kỳ vọng của isNew | Điều cần kiểm chứng |
|---|---|---|
| Tạo mới với UUID đã gán | true | Repository nhận biết insert mới |
| Sau persist/flush thành công | false sau callback | Callback đổi cờ đúng |
| Clear rồi load lại | false | PostLoad không để cờ khởi tạo true tồn tại |
| Entity detached đã load | false | Không bị ép persist như entity mới |
| Tạo object khác với ID trùng | true theo factory mới | Duplicate được xử lý theo chính sách, không vô tình update |
| Rollback sau flush | Không suy ra kết quả DB từ cờ | Retry tạo state/transaction phù hợp |
| SaveAll có nhiều entity mới | Mỗi entity được nhận diện đúng | Không coi một flag chung đại diện cả danh sách |

Với rollback, kiểm tra DB trong transaction mới và không tái sử dụng một persistence context đã thất bại. Tùy test framework, cần tránh transaction test bao quanh che mất ranh giới đang muốn khảo sát.

Nếu đo hiệu năng, quan sát SQL và số thao tác thực tế trong cùng provider/driver. Việc `isNew=true` không tự bảo đảm JDBC batch, số round trip hoặc không có SELECT do association/cascade.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Chỉ nhìn ID, bỏ qua wrapper version | Dự đoán sai nhánh save | Xét đúng thứ tự metadata của JPA module |
| Khởi tạo `Long version=0L` cho entity mới | Bị xem là không mới | Để provider quản lý version theo lifecycle |
| Primitive version zero được coi là mới | Suy luận sai trong Spring Data JPA | Dùng ID fallback hoặc wrapper phù hợp |
| Assigned ID luôn xem là detached theo nghiệp vụ | Trộn lẫn hai khái niệm | Thiết kế new detection rõ cho entity mới |
| `isNew()` luôn true | Entity cũ đi persist, có thể duplicate/error | Dùng cờ và callback đúng, kiểm thử load/detach |
| Quên PostLoad | Hàng đã load còn bị đánh dấu mới | Chuyển cờ khi load |
| Cờ transient bị lưu thành cột | Schema có state hỗ trợ ngoài ý định | Kiểm tra access strategy và @Transient đúng package |
| Bỏ kết quả save sau merge | Sửa tiếp object detached không được theo dõi | Dùng kết quả trong transaction hoặc load-and-modify |
| ExistsById rồi save để chống race | Hai transaction vẫn có thể cùng thấy chưa tồn tại | Dùng constraint và chính sách đồng thời/idempotency |
| Rollback nhưng tin cờ/version hiện tại | Retry sai nhánh hoặc state không nhất quán | Tạo lại state theo kết quả nghiệp vụ trong context mới |

## 17. Khi nào cần tùy biến sâu hơn?

Spring Data JPA cho phép tùy biến `EntityInformation`/repository factory, nhưng đây thường là lựa chọn cho hạ tầng chuyên biệt, không phải bước đầu tiên để xử lý một assigned ID đơn giản.

Ưu tiên:

1. Hiểu mapping và strategy mặc định đang dùng.
2. Dùng version thật nếu entity cần optimistic locking.
3. Dùng `Persistable` khi mô hình assigned ID cần một lifecycle marker rõ ràng.
4. Dùng đường `persist` chuyên dụng nếu tác vụ insert-only có hợp đồng chắc chắn và không cần repository tự quyết định.
5. Chỉ tùy biến factory khi có yêu cầu mà các cách trên không đáp ứng và có kiểm thử toàn diện.

Không viết một tầng nhận diện mới chỉ để che một bug do reset version hoặc deserialize entity sai. Sửa ranh giới tạo/cập nhật và dữ liệu đầu vào thường giúp mô hình dễ hiểu hơn.

## 18. Bài thực hành

Tạo ba entity test:

- Entity có generated `Long id`, không có version.
- Entity có assigned ID và `Long @Version`.
- Entity có assigned UUID, không có version, implement `Persistable`.

Thực hiện:

1. Ghi lại ID/version/isNew trước khi lưu.
2. Save, flush, ghi lại trạng thái sau callback/provider xử lý.
3. Clear và load lại, đối chiếu metadata nhận diện mới.
4. Detach một entity, sửa nó và dùng giá trị trả về của save để kiểm tra merge.
5. Trong test riêng, tạo ID trùng để xác nhận create không âm thầm trở thành update ngoài hợp đồng.
6. Thử rollback sau flush và viết quy trình retry không dựa vào cờ còn lại trong object.
7. Giải thích các thay đổi nếu dùng primitive version thay cho wrapper.

Ghi rõ phần nào là lựa chọn của Spring Data JPA, phần nào là lifecycle JPA/provider và phần nào là kết quả transaction tại database.

## 19. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Dự đoán nhánh persist/merge theo Persistable, wrapper version và ID.
- Giải thích vì sao primitive version không dùng zero để nhận diện mới trong JPA module.
- Phân biệt isNew với managed/detached, tồn tại DB và đã commit.
- Thiết kế assigned-ID entity mà không vô tình ép mọi trường hợp qua merge hoặc persist.
- Quản lý cờ transient bằng callback đúng, hiểu giới hạn sau rollback.
- Dùng kết quả save và ranh giới transaction phù hợp khi merge.
- Kiểm thử các trạng thái tạo mới, load, detach, duplicate và retry.

Nhận diện entity mới là quyết định ở ranh giới giữa repository và JPA, không phải một phép tra cứu tuyệt đối về dữ liệu. Khi ID, version và lifecycle marker có trách nhiệm rõ ràng, thao tác CRUD trở nên dễ dự đoán và an toàn hơn trước những thay đổi về cách tạo hoặc nhập entity.