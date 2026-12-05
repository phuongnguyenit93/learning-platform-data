# Bộ nhớ đệm cấp một và định danh đối tượng trong PersistenceContext

Khi hai đoạn mã trong cùng một unit of work cùng tải một khách hàng theo ID, chúng có thể nhận đúng cùng một object Java. Nếu một đoạn sửa tên trên object đó, đoạn còn lại cũng nhìn thấy thay đổi ngay, dù chưa commit database. Đây là hệ quả của việc PersistenceContext quản lý định danh entity, không đơn thuần là một tối ưu tránh SELECT.

Trong Spring Data JPA, repository làm việc thông qua `EntityManager`, còn persistence context giữ những entity managed và trạng thái cần thiết cho vòng đời của chúng. Hibernate thường gọi phần này là first-level cache, hay bộ nhớ đệm cấp một. Hiểu phạm vi và hành vi của nó giúp giải thích dirty checking, dữ liệu cũ, merge, lazy loading và những bài kiểm tra persistence tưởng như đã đọc lại database nhưng thực chất chỉ đang nhìn object trong bộ nhớ.

Bài này sử dụng Jakarta Persistence 3.1, Hibernate 6.6 và cách tích hợp transaction phổ biến của Spring làm mốc. Những tối ưu SQL cụ thể vẫn phụ thuộc provider, fetch plan và cấu hình cache.

## 1. PersistenceContext là tập entity có định danh được quản lý

JPA định nghĩa persistence context là tập các entity instance trong đó mỗi persistent entity identity có một instance duy nhất thuộc context đó. `EntityManager` là API dùng để tương tác với context và thực hiện các thao tác vòng đời. [Jakarta Persistence 3.1: Persistence Context](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

Có thể hình dung khái quát:

```text
PersistenceContext A
    |
    +--> Customer có ID 10 ------> object Java X
    +--> Customer có ID 20 ------> object Java Y
    +--> PurchaseOrder ID 10 ----> object Java Z
```

`Customer` ID 10 và `PurchaseOrder` ID 10 là hai identity khác nhau. Số ID không tự có ý nghĩa toàn cục ngoài loại entity và persistence unit tương ứng.

Mô hình trên chỉ minh họa identity map, không phải cấu trúc nội bộ đầy đủ. Provider có thể còn giữ thông tin loaded state, snapshot, collection và các cấu trúc phục vụ đồng bộ thay đổi.

Một entity có ID không tự động là managed. Một object mới do JSON tạo ra hoặc một object đã rời context vẫn có thể mang ID, nhưng context hiện tại không quản lý chính instance đó.

## 2. Vì sao gọi là bộ nhớ đệm cấp một?

Hibernate xem tập entity managed của một `Session` như first-level cache. Khác cache cấp hai, nó gắn với phiên làm việc/persistence context hiện tại, không mặc định là nơi chia sẻ object giữa tất cả request trong ứng dụng. [Hibernate 6.6: Cache Levels](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Cache.html).

So sánh:

| Thành phần | Phạm vi và nội dung khái quát |
|---|---|
| First-level cache / PersistenceContext | Entity instance managed trong context cụ thể. |
| Second-level cache | Trạng thái entity hoặc dữ liệu cache được chia sẻ theo cấu hình của provider. |
| Query cache | Kết quả truy vấn theo cơ chế cache riêng khi được hỗ trợ và bật. |
| Database buffer/cache | Dữ liệu và trang bộ nhớ do database quản lý. |

Các lớp này không đồng nghĩa. Tắt cache cấp hai không tắt identity map của persistence context. Bật query cache cũng không tạo quyền chia sẻ cùng một object managed giữa các context.

Từ “cache” dễ khiến người học nghĩ phải có TTL hoặc cấu hình bật/tắt riêng. Với persistence context, vấn đề chính là entity đang được quản lý trong context nào và đến khi nào, không phải mỗi object tự hết hạn sau một số giây.

## 3. Entity mẫu và repository

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_code", nullable = false, unique = true)
    private String customerCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Version
    private Long version;

    protected Customer() {
    }

    public Customer(String customerCode, String displayName) {
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String displayName) {
        this.displayName = displayName;
    }
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
    Optional<Customer> findByCustomerCode(String customerCode);
}
```

Ví dụ rút gọn validation nghiệp vụ để tập trung vào lifecycle. Ràng buộc unique và những đặc điểm schema cần được tạo bằng cơ chế quản lý schema của dự án, không chỉ giả định annotation đã thay đổi database tồn tại.

`@Version` hỗ trợ kiểm soát cập nhật cạnh tranh theo mapping. Nó không làm persistence context tự kiểm tra database ở mỗi lần gọi getter.

## 4. Cùng identity trong cùng context cho cùng instance

Trong một transaction/persistence context phù hợp:

```java
Customer first = entityManager.find(Customer.class, customerId);
Customer second = entityManager.find(Customer.class, customerId);

boolean sameReference = first == second;
```

Nếu entity tồn tại và vẫn được quản lý trong cùng context, hai tham chiếu cùng đại diện cho instance managed đó. JPA quy định `find` trả entity từ persistence context nếu nó đã có ở đó. [Jakarta Persistence: EntityManager.find](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html).

```text
first  ----+
           +----> Customer object X
second ----+
```

Khi gọi:

```java
first.rename("An Nguyễn");
```

thì:

```java
second.getDisplayName();
```

đọc cùng trạng thái Java đã đổi, không cần chờ UPDATE hoặc commit mới nhìn thấy trong chính object này.

Tính chất này giúp một unit of work không vô tình có hai bản managed độc lập của cùng identity rồi mỗi bản giữ một trạng thái khác nhau. Tuy nhiên, code vẫn phải quản lý các object detached hoặc DTO có cùng ID được đưa từ bên ngoài vào.

## 5. ==, equals và persistent identity không phải một khái niệm

| Cách so sánh | Câu hỏi nó trả lời |
|---|---|
| `a == b` | Có cùng một object reference trong JVM không? |
| `a.equals(b)` | Chính sách equality mà lớp Java định nghĩa có coi chúng bằng nhau không? |
| Cùng persistent identity | Có biểu diễn cùng entity identity trong mô hình persistence tương ứng không? |

Hai instance từ hai persistence context khác nhau có thể cùng ID nhưng `a != b`. Giá trị `equals` phụ thuộc implementation của entity, không phải được JPA tự động quyết định cho mọi lớp.

Ngược lại, trong một context, cùng instance sẽ làm `==` đúng. Điều này không thay thế nhu cầu thiết kế `equals/hashCode` khi dùng entity trong `Set`, so sánh qua nhiều context hoặc làm việc với proxy.

Không dùng một test `equals` đậu để chứng minh identity map hoạt động. Nếu muốn kiểm tra cùng instance, dùng assertion cùng reference như `isSameAs`.

Cũng không đưa association mutable vào `equals/hashCode` một cách máy móc. Nó có thể gây tải lazy, recursion và thay đổi hash khi graph hoặc ID thay đổi.

## 6. find khác với cache mọi kết quả truy vấn

Giả sử đã có `Customer` ID 10 trong context. Lời gọi `find(Customer.class, 10)` thông thường có thể dùng instance đó mà không cần một lượt tìm theo ID mới ở database.

Nhưng một JPQL query vẫn có thể cần SQL để xác định tập kết quả:

```java
Customer fromQuery = entityManager.createQuery("""
        select c
        from Customer c
        where c.customerCode = :code
        """, Customer.class)
        .setParameter("code", "C-010")
        .getSingleResult();
```

Nếu kết quả chứa identity đã managed, provider trả hoặc tái sử dụng representation managed thích hợp của identity đó. Điều này không có nghĩa provider đã có một cache ánh xạ mọi câu JPQL và tham số sang danh sách kết quả.

Hai việc khác nhau đang diễn ra:

```text
Chọn những identity thỏa điều kiện query
                  |
                  v
Đưa entity của những identity đó vào kết quả
                  |
                  v
Tái sử dụng instance nếu identity đã managed
```

Vì vậy:

- Cùng instance không chứng minh query không phát SQL.
- Thấy SQL SELECT không chứng minh provider tạo một object managed mới cho identity đã có.
- Count, aggregate và scalar query có mục tiêu khác với tìm entity theo ID.
- Query cache là khả năng riêng, không phải tên khác của persistence context.

Số SQL còn chịu tác động của flush trước query, fetch plan, lock, cache và provider. Không suy một quy tắc đếm query tuyệt đối chỉ từ việc method được gọi hai lần.

## 7. Dirty checking liên hệ với context như thế nào?

Một entity managed có thể được sửa thông qua method nghiệp vụ:

```java
@Transactional
public void renameCustomer(Long id, String newName) {
    Customer customer = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

    customer.rename(newName);
}
```

Ví dụ giả định service là bean được gọi qua cơ chế transaction thích hợp. Provider theo dõi những thay đổi của entity managed và đồng bộ theo flush/transaction. Không cần gọi save sau mọi setter để JPA biết có thay đổi.

Persistence context không chỉ trả object từ bộ nhớ; nó là môi trường quản lý trạng thái phục vụ đồng bộ. Nếu instance đã detached, cùng một lời gọi `rename` không còn được context đó tự theo dõi như trước.

### Flush không phải refresh hoặc clear

- `flush()` đồng bộ các thay đổi cần thiết tới database theo context/transaction hiện tại.
- Nó không tự loại entity ra khỏi context.
- Nó không tự đọc lại mọi entity để thay bằng trạng thái mới nhất từ nguồn khác.
- Nó không tự commit transaction.

JPA nêu việc đồng bộ persistence context với database không tự là refresh những entity đang managed. [Jakarta Persistence 3.1: Synchronization](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

Sau flush, hai lần `find` cùng identity trong context đó vẫn có thể trả đúng cùng instance như trước.

## 8. contains kiểm tra instance managed, không kiểm tra hàng tồn tại

```java
boolean managed = entityManager.contains(customer);
```

`contains` trả lời chính instance được đưa vào có thuộc context hiện tại theo trạng thái managed hay không. Nó không thay thế `existsById` hoặc một kiểm tra database.

Ví dụ:

| Tình huống | Ý nghĩa của contains |
|---|---|
| Entity mới vừa được persist phù hợp | Có thể đã managed dù INSERT còn phụ thuộc lịch đồng bộ. |
| Entity tải từ context hiện tại | Managed nếu chưa bị detach/remove theo lifecycle. |
| Object detached vẫn có ID hợp lệ | Không managed trong context này. |
| Object khác cùng ID với entity managed | Không được coi là managed chỉ vì ID bằng nhau. |
| Reference trả từ getReference | Có thể thuộc context, không tự chứng minh hàng đã được đọc và tồn tại. |

Một entity bị remove có ngữ nghĩa riêng; `contains` không phải phép kiểm tra “SQL DELETE đã commit chưa”. Hiệu lực lifecycle trong context có thể xuất hiện trước khi thay đổi database được hoàn tất.

Không dùng việc `contains` false làm lý do tự INSERT một hàng mới cùng ID. Instance detached và bản ghi chưa tồn tại là hai câu hỏi khác nhau.

## 9. detach và clear thay đổi định danh trong context

### Detach một entity

```java
entityManager.flush();
entityManager.detach(customer);
```

Sau detach, thay đổi tiếp trên object đó không được context hiện tại tự đồng bộ như một entity managed. Tham chiếu Java vẫn tồn tại; detach không đặt biến thành null và không xóa hàng database.

Các object khác đang tham chiếu `customer` vẫn giữ tham chiếu đó. Detach cũng không có nghĩa toàn bộ graph chắc chắn được detach trừ khi cascade/lifecycle tương ứng áp dụng.

### Clear toàn bộ context

```java
entityManager.flush();
entityManager.clear();
```

Clear làm các entity managed rời context. Nó không phải DELETE toàn bộ database và cũng không có nghĩa commit transaction.

Nếu muốn giữ những thay đổi đang chờ, cần flush theo ranh giới được thiết kế trước khi clear. Các thay đổi chưa được đồng bộ có thể bị mất khỏi quá trình quản lý. Tuy nhiên, không suy rằng “chưa gọi flush tường minh” thì chắc chắn provider chưa từng phát SQL; đồng bộ có thể xảy ra ở những thời điểm khác theo cấu hình. [Jakarta Persistence: clear và detach](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html).

### Đọc lại sau clear

```java
Customer oldReference = customer;
entityManager.flush();
entityManager.clear();

Customer loadedAgain = entityManager.find(Customer.class, oldReference.getId());
```

`loadedAgain` thuộc context sau khi clear. `oldReference` vẫn là object detached cũ. Hai object có thể cùng identity mà không cùng reference.

Đọc lại sau clear có thể còn sử dụng cache cấp hai nếu được cấu hình. Vì vậy, “clear xong” không đồng nghĩa bảo đảm mọi lần đọc sau đều tới SQL database nếu mục tiêu test là đo tầng đó.

## 10. Refresh giữ instance nhưng nạp lại trạng thái

```java
entityManager.refresh(customer);
```

Refresh làm mới trạng thái của entity managed từ database theo ngữ nghĩa JPA và điều kiện transaction hiện tại. Khác clear, bạn vẫn làm việc với cùng instance, nhưng giá trị persistent của nó được nạp lại.

Cần thận trọng vì refresh có thể ghi đè thay đổi cục bộ chưa được lưu. Nó không phải thao tác vô hại để gọi sau mọi method đọc.

Nếu transaction có isolation tạo một snapshot đọc nhất định, việc dữ liệu nhìn thấy là gì còn phụ thuộc database và transaction đó. Không diễn giải refresh như bảo đảm đọc mọi thay đổi mới nhất ngoài hệ thống, bất kể isolation.

So sánh:

| Thao tác | Giữ entity managed? | Đồng bộ thay đổi đang chờ? | Mục đích chính |
|---|---|---|---|
| `flush` | Có, thông thường | Có, theo cơ chế flush | Đẩy thay đổi xuống database. |
| `refresh` | Có | Có thể ghi đè thay đổi cục bộ | Nạp lại trạng thái entity. |
| `detach` | Không cho instance đó | Không tự là flush | Tách một instance khỏi context. |
| `clear` | Không cho các entity trong context | Không tự là flush | Tách toàn bộ entity được quản lý. |

Bảng là mô hình khái quát; cascade, trạng thái entity và điều kiện transaction vẫn phải được xét ở từng operation.

## 11. Dữ liệu cũ khi database thay đổi bên ngoài context

Giả sử context đã tải:

```text
Customer ID 10, displayName = "Tên cũ"
```

Một tác vụ khác cập nhật hàng đó trong database. Object trong context hiện tại không tự nhận một push notification để đổi field.

Ngay cả khi một query được thực thi, không được mặc định nó sẽ refresh mọi giá trị của entity đã managed. Hệ thống có thể giữ trạng thái representation hiện tại cho identity đó. Đây là lý do bạn có thể nhìn thấy SELECT trong log nhưng object vẫn giữ giá trị cũ.

Những nguồn thay đổi ngoài sự theo dõi thông thường gồm:

- Transaction khác của ứng dụng.
- Job SQL hoặc công cụ quản trị.
- Trigger hoặc quy trình tích hợp.
- JPQL bulk update/delete.
- JDBC hoặc native update không được phối hợp với state managed.

Không giải quyết mọi trường hợp bằng cách tắt cache cấp hai, vì dữ liệu cũ có thể nằm ngay trong context cấp một.

Cần chọn hành động theo use case: giữ unit of work ngắn, refresh entity có chủ đích, clear và đọc lại khi phù hợp, hoặc thiết kế transaction/locking phù hợp. Mỗi lựa chọn có tác động tới thay đổi chưa lưu và tính nhất quán.

## 12. Bulk update và clearAutomatically

Một method Spring Data JPA có thể thực hiện bulk update:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
        update Customer c
        set c.displayName = :name
        where c.id = :id
        """)
int renameInBulk(@Param("id") Long id, @Param("name") String name);
```

Đây là đoạn method để đặt trong repository, cần các import `Modifying`, `Query`, `Param` và một ranh giới transaction ghi phù hợp. Ví dụ chỉ minh họa cơ chế đồng bộ context, chưa đưa ra chính sách version cho bulk update.

`flushAutomatically` yêu cầu flush context trước operation; `clearAutomatically` yêu cầu clear sau operation theo cấu hình Spring Data. Chúng mặc định không cùng tự được bật. [Spring Data JPA 3.5: Modifying](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/Modifying.html).

Vì clear áp dụng cho context chứ không chỉ một hàng vừa được update, những entity khác trong use case cũng có thể trở thành detached. Tham chiếu cũ vẫn không tự đổi thành object đã đọc lại.

Không thêm hai cờ này vào mọi modifying query như một nghi thức. Hãy xác định việc flush toàn context có phù hợp không, caller có đang giữ graph managed cần dùng tiếp không và version/optimistic locking được xử lý thế nào.

## 13. Merge không gắn lại nguyên object đầu vào

Xét entity đã detached:

```java
customer.rename("Tên gửi từ bên ngoài");
Customer managedCopy = entityManager.merge(customer);
```

Merge sao chép trạng thái thích hợp vào một instance managed theo JPA và trả instance đó. Object đầu vào không tự trở thành managed chỉ vì đã được truyền vào merge.

```text
customer: object detached
            |
            | merge state
            v
managedCopy: instance managed trong context hiện tại
```

Nếu context đã có entity cùng identity, managed instance sẵn có có thể là đích nhận trạng thái. Điều này phù hợp nguyên tắc một identity chỉ có một instance managed trong context.

Với `repository.save`, nếu nó chọn đường merge, hãy dùng kết quả trả về thay vì mặc định đầu vào đã được gắn lại. Entity có ID hoặc dữ liệu đầy đủ vẫn không đủ để suy `contains(input)` sẽ true sau merge.

Nhận nguyên một entity từ request rồi merge toàn bộ cũng có rủi ro ghi đè field hoặc association ngoài ý định. Một use case cập nhật thường có thể tải entity managed, kiểm tra quyền/invariant và áp dụng những thay đổi được phép từ command/DTO, thay vì xem merge như bộ xử lý PATCH tự động.

## 14. PersistenceContext và transaction trong Spring

Hai khái niệm liên hệ chặt nhưng không đồng nhất:

```text
Transaction: ranh giới đồng bộ, commit/rollback và tương tác database
PersistenceContext: tập entity managed cùng vòng đời quản lý
```

Trong cách dùng Spring phổ biến, repository tham gia một transaction service và dùng entity manager phù hợp của transaction đó. Một shared `EntityManager` được inject có thể là proxy phân giải tới entity manager thực đang gắn với transaction hiện tại. [Spring Framework 6.2: JPA Integration](https://docs.spring.io/spring-framework/reference/6.2/data-access/orm/jpa.html).

Vì thế, cùng một field `EntityManager` proxy trong service singleton không chứng minh mọi request dùng cùng context. Không dùng object identity của proxy được inject để suy identity của persistence context bên dưới.

Những trường hợp cần chú ý:

- Hai lời gọi repository nằm trong cùng transaction service có thể cùng dùng context đó.
- Hai lời gọi độc lập không có transaction ngoài không tự có cam kết dùng chung một context suốt use case.
- `REQUIRES_NEW` hoặc nhiều persistence unit có thể tạo phạm vi khác.
- Extended context hoặc cơ chế giữ entity manager qua request có thể kéo dài context vượt một transaction theo cấu hình.

Không rút gọn thành “context luôn bằng transaction” cho mọi kiến trúc. Hãy xác định lifecycle thật trong ứng dụng.

`EntityManager` thực không phải tài nguyên mutable được phép dùng tùy tiện giữa nhiều thread. Shared proxy của Spring không biến entity managed và graph Java thành thread-safe. Khi xử lý async, truyền ID hoặc dữ liệu thích hợp rồi mở unit of work phù hợp ở nơi thực thi.

## 15. Kiểm tra identity và detach bằng integration test

Ví dụ test dùng repository cùng `EntityManager` trong `@DataJpaTest`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class PersistenceContextIdentityTest {

    @Autowired
    CustomerRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void returnsSameInstanceInsideOneContext() {
        Customer saved = repository.saveAndFlush(
                new Customer("C-001", "Tên ban đầu"));
        Long id = saved.getId();
        entityManager.clear();

        Customer first = repository.findById(id).orElseThrow();
        Customer second = repository.findById(id).orElseThrow();

        assertThat(second).isSameAs(first);
        assertThat(entityManager.contains(first)).isTrue();

        first.rename("Tên đã đổi");
        assertThat(second.getDisplayName()).isEqualTo("Tên đã đổi");
    }

    @Test
    void clearSeparatesOldReferenceFromNewManagedInstance() {
        Customer first = repository.saveAndFlush(
                new Customer("C-002", "Tên ban đầu"));
        Long id = first.getId();

        entityManager.clear();
        Customer second = repository.findById(id).orElseThrow();

        assertThat(second).isNotSameAs(first);
        assertThat(second.getId()).isEqualTo(first.getId());
        assertThat(entityManager.contains(first)).isFalse();
        assertThat(entityManager.contains(second)).isTrue();

        first.rename("Chỉ đổi object detached");
        assertThat(second.getDisplayName()).isEqualTo("Tên ban đầu");
    }
}
```

Test giả định có cấu hình ứng dụng, database kiểm thử và mapping schema thích hợp. Nó kiểm tra object identity và trạng thái managed trong transaction test; chưa assert số SELECT cụ thể hoặc hành vi cache cấp hai.

Nếu mục tiêu là kiểm tra dữ liệu sau một lần cập nhật thật, flush và clear theo trình tự có chủ đích rồi đọc lại. Nếu mục tiêu là chứng minh SQL chạm database, cần quan sát thêm SQL/statistics và cấu hình các cache liên quan, không chỉ dựa vào clear.

Không sửa entity trong test rồi đọc cùng reference để kết luận mapping UPDATE đã hoạt động. Bạn có thể mới chứng minh Java setter đổi field trong bộ nhớ.

## 16. Context lớn và bộ nhớ

Entity managed và các cấu trúc theo dõi của nó chiếm bộ nhớ. Một tác vụ đọc hoặc ghi hàng trăm nghìn entity trong một context kéo dài có thể giữ graph và snapshot rất lớn.

Một mẫu xử lý theo lô có thể dùng:

```text
Xử lý một nhóm entity
        |
        v
flush nếu cần giữ các thay đổi
        |
        v
clear context theo ranh giới đã thiết kế
        |
        v
xử lý nhóm tiếp theo
```

Flush/clear không tự commit từng lô. Nếu toàn bộ vẫn nằm trong một transaction lớn, lock, thời gian transaction, rollback và những tài nguyên database khác còn phải được tính riêng.

Clear cũng không làm JVM giải phóng object mà code khác vẫn giữ trong một danh sách lớn. Nó chỉ loại state quản lý khỏi context theo cơ chế tương ứng; quyền thu gom bộ nhớ còn phụ thuộc các reference còn lại.

Không clear tùy tiện giữa một use case đang cần graph managed, vì những thay đổi sau đó có thể không còn được theo dõi và lazy association có thể không dùng được như trước.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu phù hợp |
|---|---|
| Cùng ID ở mọi request luôn là cùng object Java. | Bảo đảm identity managed gắn với context cụ thể, không toàn JVM. |
| Gọi query hai lần thì lần sau không có SQL. | First-level cache không phải cache mọi result set. |
| Có SELECT nghĩa object chắc chắn được refresh. | Query có thể tái dùng representation managed hiện có. |
| Flush là xóa cache. | Flush đồng bộ thay đổi; entity thường vẫn managed. |
| Clear là commit hoặc xóa database. | Clear detach các entity trong context, không làm hai việc đó. |
| Contains true nghĩa hàng đã commit. | Contains nói về trạng thái instance trong context. |
| Merge làm object đầu vào trở thành managed. | Kết quả trả về mới là instance managed cần sử dụng. |
| Tắt cache cấp hai sẽ hết mọi dữ liệu cũ. | Context cấp một vẫn có thể giữ trạng thái chưa refresh. |
| Entity có ID là managed. | ID không chứng minh instance thuộc context hiện tại. |
| Context an toàn đa luồng vì repository singleton. | Entity manager thực và entity mutable vẫn cần ranh giới sử dụng đúng. |

## 18. Tự kiểm tra cách hiểu

**Hai lần find cùng ID trong cùng context trả hai object managed độc lập đúng không?**

Không. Context duy trì một instance managed cho cùng persistent identity; các tham chiếu thường cùng trỏ vào instance đó.

**Cùng object nhận từ JPQL có nghĩa query không chạy SQL không?**

Không. Chọn tập kết quả và tái dùng instance entity là hai công việc khác nhau.

**Nếu context đã giữ tên cũ, một transaction khác cập nhật tên thì getter có tự lấy tên mới không?**

Không. Getter thường đọc object hiện có. Cần một chiến lược đọc/refresh/context phù hợp và vẫn xét isolation của transaction.

**Sau clear, object cũ còn tồn tại có được dirty checking tiếp không?**

Không như entity managed của context đó. Nó là reference cũ đã detached; object đọc lại có thể là một instance khác.

**Vì sao dùng kết quả repository.save quan trọng khi có merge?**

Vì merge trả instance managed nhận trạng thái; input không tự được gắn lại chỉ do lời gọi đó.

**Flush rồi clear có bảo đảm mỗi lô đã commit không?**

Không. Commit phụ thuộc ranh giới transaction. Flush/clear xử lý đồng bộ và trạng thái context, không tự chia transaction.

**Một EntityManager được inject vào service singleton có nghĩa mọi request dùng chung context không?**

Không. Hạ tầng Spring thường dùng proxy phân giải tới entity manager theo phạm vi hiện tại. Cần xác định transaction và cấu hình lifecycle thực tế.

Bộ nhớ đệm cấp một trước hết bảo vệ tính nhất quán định danh và trạng thái managed trong một unit of work. Khi phân biệt nó với query cache, transaction và database, bạn có thể giải thích chính xác hơn vì sao hai tham chiếu cùng đổi, vì sao dữ liệu vẫn cũ và khi nào cần flush, detach, clear hoặc refresh.