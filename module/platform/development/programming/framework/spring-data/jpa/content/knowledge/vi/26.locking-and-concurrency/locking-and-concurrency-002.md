# Khóa lạc quan bằng @Version

Khi hai giao dịch cùng đọc một entity rồi cập nhật từ bản đọc của mình, giao dịch ghi sau có thể làm mất thay đổi của giao dịch trước. Khóa lạc quan dùng một giá trị version để phát hiện bản cập nhật đã cũ thay vì âm thầm ghi đè.

Trong JPA, `@Version` cho provider biết thuộc tính nào đại diện cho revision của entity. Với Spring Data JPA, cơ chế này hoạt động trong lifecycle persistence; không cần gọi một method repository đặc biệt cho mọi cập nhật thông thường.

Bài học giải thích SQL khái niệm, transaction, xử lý xung đột và kiểm thử hai giao dịch. Nó cũng phân biệt phạm vi bảo vệ một entity với những rule liên quan nhiều hàng, client chỉnh sửa lâu và các đường ghi trực tiếp ngoài ORM.

## 1. Vấn đề lost update

Giả sử tồn kho ban đầu là `10`. Hai giao dịch cùng đọc giá trị đó:

| Bước | T1 | T2 |
|---:|---|---|
| 1 | Đọc quantity=10 | |
| 2 | | Đọc quantity=10 |
| 3 | Giữ 3, tính quantity=7 | |
| 4 | | Giữ 4, tính quantity=6 |
| 5 | Ghi 7 và commit | |
| 6 | | Ghi 6 và commit nếu không có cơ chế phát hiện phù hợp |

Kết quả `6` đã bỏ mất lần giảm `3` của T1. Nếu cả hai giữ chỗ thành công, kết quả đúng theo hai ý định phải là `3`.

Hành vi cụ thể còn phụ thuộc isolation, câu SQL và engine. Tuy nhiên, không nên dựa vào “thường không có hai người sửa cùng lúc” để bảo vệ dữ liệu có thể cập nhật đồng thời.

`@Version` bổ sung một điều kiện: chỉ được ghi nếu revision trong database vẫn là revision mà transaction đang cập nhật dựa vào.

## 2. Cơ chế so sánh và tăng version

Giả sử mỗi transaction đọc:

```text
id = 100
available_quantity = 10
version = 7
```

SQL khái niệm của T1:

```sql
update inventory_item
set available_quantity = 7,
    version = 8
where id = 100
  and version = 7;
```

Nếu cập nhật một hàng, T1 thành công và hàng có version `8`. T2 sau đó vẫn dựa trên version `7`:

```sql
update inventory_item
set available_quantity = 6,
    version = 8
where id = 100
  and version = 7;
```

Không còn hàng phù hợp, nên provider phát hiện xung đột thay vì chấp nhận lost update.

Các câu SQL là mô hình giải thích. Provider có thể dùng tham số, cập nhật thêm cột hoặc chọn cách xử lý version khác theo mapping. Điều cần bảo vệ là việc kiểm tra revision cũ và cập nhật revision mới theo lifecycle. [Version attributes của Jakarta Persistence](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Không tự viết `entity.setVersion(entity.getVersion() + 1)` để bật cơ chế. Version trong object do provider quản lý.

## 3. Mapping entity có version

```java
package com.example.inventory;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "inventory_item")
public class InventoryItem {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public InventoryItem(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("initial quantity must not be negative");
        }
        this.availableQuantity = initialQuantity;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (availableQuantity < quantity) {
            throw new IllegalStateException("not enough stock");
        }
        this.availableQuantity -= quantity;
    }

    public Long getId() {
        return id;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public Long getVersion() {
        return version;
    }
}
```

Ví dụ dùng numeric `Long` vì revision dễ diễn giải và có thể null ở entity chưa được ghi. Khi ghi mới, provider khởi tạo version theo cơ chế tương ứng; không đặt một giá trị ban đầu tùy ý chỉ để điều khiển nhận diện entity mới.

Theo Jakarta Persistence 3.1, các kiểu version portable gồm những kiểu số nguyên được quy định và `java.sql.Timestamp`. Mỗi entity/hierarchy nên có một version mapping phù hợp, đặt trên bảng chính theo quy tắc portable. [API Version](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Version.html)

Các phiên bản/provider có thể hỗ trợ thêm kiểu khác. Nếu chọn khả năng mở rộng, ghi rõ dependency và kiểm thử tổ hợp thực tế thay vì suy ra nó portable trên mọi JPA implementation.

## 4. Dùng trong Spring Data JPA

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryRepository extends JpaRepository<InventoryItem, Long> {
}
```

Service:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(Long id, int quantity) {
        InventoryItem item = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("item not found"));
        item.reserve(quantity);
    }
}
```

Entity được load và sửa trong cùng transaction. Dirty checking đồng bộ thay đổi và áp dụng kiểm tra version khi provider ghi dữ liệu; không cần gọi save bắt buộc để kích hoạt cơ chế trên managed entity.

Một transaction service cũng cho phép rollback những thay đổi DB khác thuộc cùng unit of work khi xung đột xảy ra. Nếu đọc và ghi ở những transaction tách rời mà không giữ revision phù hợp, hợp đồng sẽ khác và cần được thiết kế rõ.

## 5. Khóa lạc quan không phải không có khóa DB

Tên “lạc quan” mô tả cách ứng dụng giả định xung đột không xảy ra ở phần lớn lần đọc, rồi kiểm tra khi cần ghi hoặc xác minh version.

Nó không có nghĩa UPDATE hoàn toàn không lấy khóa. Database vẫn dùng cơ chế khóa/MVCC cần thiết cho việc ghi. Điều khác là ứng dụng không mặc định giữ một pessimistic read/write lock kéo dài ngay từ lúc đọc entity thông thường.

So sánh:

| Góc nhìn | Optimistic bằng version | Pessimistic theo cơ chế DB |
|---|---|---|
| Khi phát hiện/điều phối cạnh tranh | Kiểm tra revision ở lúc ghi/kiểm tra lock | Yêu cầu khóa theo lock mode khi truy cập |
| Khi gặp cạnh tranh | Có thể báo conflict, cần xử lý/retry | Có thể chờ, timeout hoặc deadlock |
| Hợp với | Xung đột không quá thường xuyên, transaction ngắn | Một số vùng dữ liệu cạnh tranh cần điều phối sớm |
| Có bảo vệ mọi invariant không? | Không, phụ thuộc phạm vi version | Không, phụ thuộc dữ liệu/phạm vi khóa |

Không chọn cơ chế chỉ từ một bảng ưu/nhược điểm. Đo tỷ lệ conflict, thời gian giữ transaction và khả năng retry của nghiệp vụ.

## 6. Xung đột có thể xuất hiện ở flush hoặc commit

Provider có thể trì hoãn SQL. Vì vậy:

```java
item.reserve(quantity);
```

chưa chắc là vị trí ném lỗi. Thậm chí method nghiệp vụ có thể đã chạy xong phần thân nhưng transaction interceptor còn phải flush/commit trước khi trả kết quả cho caller.

JPA `OptimisticLockException` có thể xuất hiện ở một API call, flush hoặc commit; transaction đang hoạt động được đánh dấu rollback. [API OptimisticLockException](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OptimisticLockException.html)

Qua Spring integration, lỗi có thể được dịch sang nhóm exception optimistic locking của Spring, như `ObjectOptimisticLockingFailureException` hoặc subtype phù hợp. Đừng bắt một exception class của Hibernate ở một dòng cố định rồi bỏ qua lỗi ở transaction boundary.

Nếu cần phát hiện sớm ở một điểm cụ thể, có thể flush tường minh. Nhưng flush không commit và cũng không biến transaction đã lỗi thành có thể tiếp tục sử dụng bình thường.

## 7. Không nuốt conflict để trả thành công

Mẫu xử lý không phù hợp:

```text
bắt optimistic lock exception
  → log nhẹ
  → tiếp tục dùng entity/context cũ
  → trả kết quả thành công
```

Giao dịch có thể đã rollback-only và state trong bộ nhớ không còn đại diện cho dữ liệu đã commit.

Lựa chọn thường gặp:

- Trả một kết quả xung đột theo hợp đồng API và yêu cầu tải lại dữ liệu.
- Retry toàn unit of work khi ý định có thể được thực hiện lại an toàn.
- Chuyển sang cơ chế xử lý cạnh tranh khác nếu conflict cao và retry không phù hợp.

Không gửi thông báo “đã giữ chỗ” hoặc thực hiện tác động ngoài DB trước khi biết kết quả giao dịch nếu chúng không thể hoàn tác. Có thể dùng outbox/after-commit cùng chính sách phù hợp cho hệ thống.

## 8. Retry phải đọc lại trong transaction mới

Với ví dụ T1 giữ `3` và T2 giữ `4`:

```text
T1 commit: stock=7
T2 conflict
T2 thử lại với transaction mới:
  đọc stock=7 và version mới
  kiểm tra nghiệp vụ
  giữ 4 → stock=3 nếu vẫn hợp lệ
```

Không chỉ sửa version của entity T2 từ `7` thành `8` rồi ghi giá trị `6` đã tính từ bản cũ. Làm vậy bỏ qua bước đọc lại và vẫn có thể làm mất thay đổi.

Một quy trình retry cần:

1. Kết thúc transaction thất bại.
2. Mở context/transaction mới.
3. Đọc lại toàn dữ liệu cần ra quyết định.
4. Thực hiện lại command theo ý định gốc.
5. Có giới hạn lần thử, thời gian và backoff phù hợp.
6. Có cơ chế chống lặp tác động nghiệp vụ nếu cần.

Retry thường được đặt ở một lớp ngoài transactional attempt để mỗi lần thật sự có transaction mới. Không bọc một vòng lặp quanh `flush` trong cùng transaction đã bị đánh dấu rollback.

Không phải mọi command đều nên tự retry. Một form chỉnh sửa dựa trên dữ liệu cũ của người dùng thường cần họ xem thay đổi mới thay vì tự ghi đè sau khi server load lại.

## 9. Version của transaction và version mà client đã đọc

Giả sử người dùng mở một form lúc version `5`. Một người khác sửa dữ liệu thành version `6`. Sau đó request cập nhật đầu tiên mới tới server.

Nếu server chỉ load bản mới nhất `6`, gán các field từ form cũ và commit, kiểm tra JPA có thể thành công vì trong transaction mới không ai đổi version `6`. Ý định cũ của client chưa được phát hiện.

Để bảo vệ trường hợp này, API cần mang revision mà client đã dựa vào, chẳng hạn `expectedVersion`. Server so sánh nó với entity đang load trước khi áp dụng command. Kiểm tra JPA khi ghi vẫn cần giữ để bảo vệ khoảng race sau bước so sánh.

Ví dụ rút gọn trong service transactional:

```java
if (!java.util.Objects.equals(expectedVersion, item.getVersion())) {
    throw new IllegalStateException("client revision is stale");
}
item.reserve(quantity);
```

Đây là kiểm tra hợp đồng request, không phải thao tác gán vào field `@Version`. Nếu expectedVersion bắt buộc, validate nó ngay từ đầu thay vì cho null có nghĩa bỏ qua ngoài ý định.

Nếu response cần trả version mới trong cùng method, có thể flush trước khi tạo DTO để provider cập nhật version trong instance. Phải giữ hiểu biết rằng commit còn có thể thất bại sau flush, và không thêm flush vào mọi đường chỉ vì một ví dụ cần revision cho response.

## 10. Detached entity và merge

Một entity được load ở context cũ có version đi kèm. Khi merge, provider phải kiểm tra version để phát hiện bản sao đã stale theo hợp đồng JPA.

Cần nhớ:

- `save` trên một detached entity có thể chọn merge.
- Merge trả về managed instance nhận state; input không tự trở thành chính instance đó.
- Version null hoặc bị client ghi đè có thể làm nhận diện trạng thái sai.
- Merge không phải một partial update chỉ những field client thật sự muốn sửa.

Đối với API, DTO command rồi load-and-modify thường giúp kiểm soát field được phép thay đổi và expected version rõ hơn việc deserialize toàn entity từ payload rồi save.

Không dùng một setter version công khai như cách “giải quyết” lỗi stale revision. Revision là dữ liệu dùng để phát hiện xung đột, không phải một số client được nâng lên để giành quyền ghi.

## 11. Có cần thêm @Lock không?

Với entity versioned được sửa thông thường, provider đã kiểm tra version ở lần ghi. Không cần `@Lock(OPTIMISTIC)` cho mọi `findById` chỉ để UPDATE có version predicate.

Explicit lock mode hữu ích khi cần kiểm tra version của entity đã đọc dù không sửa nó, hoặc cần chủ động tăng revision theo một hợp đồng cụ thể.

Ví dụ repository method:

```java
import java.util.Optional;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Lock(LockModeType.OPTIMISTIC)
@Query("select i from InventoryItem i where i.id = :id")
Optional<InventoryItem> findForVersionCheck(@Param("id") Long id);
```

Đoạn method được đặt trong repository interface và gọi trong transaction thích hợp. `OPTIMISTIC_FORCE_INCREMENT` còn yêu cầu tăng version dù không có thay đổi business field theo cách thông thường. Dùng lock mode nếu cần hành vi đó, không tự tăng field version. [Locking trong Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/locking.html)

Không diễn giải optimistic lock mode thành `SELECT FOR UPDATE`. Đó là một cơ chế khác với các lock mode pessimistic.

## 12. Phạm vi version không tự lan ra mọi entity con

Một version trên `Order` không mặc nhiên tăng cho mọi thay đổi trực tiếp ở từng `OrderLine` trong mọi mapping. Ownership của quan hệ, entity nào được cập nhật và chính sách provider ảnh hưởng việc tăng version.

Nếu invariant cần một aggregate revision chung:

- Xác định mọi đường thay đổi state liên quan.
- Chọn entity/version đại diện cho invariant.
- Dùng quy trình cập nhật/force-increment hoặc cơ chế khóa phù hợp cho mọi writer tham gia.
- Kiểm thử cả thay đổi trực tiếp vào entity con hoặc inverse side.

`@Version` trên từng hàng cũng không tự ngăn write skew khi hai transaction sửa hai hàng khác nhau nhưng cùng làm sai một rule toàn nhóm. Các entity không có version trong graph không nhận được bảo vệ chỉ vì root của một graph khác có version.

Cần constraint, isolation/locking hoặc điểm điều phối tương ứng với phạm vi nghiệp vụ.

## 13. Bulk update, native SQL và JDBC là đường riêng

Một JPQL bulk update hoặc câu SQL trực tiếp thường không chạy dirty checking của từng entity. Không tự có cùng version predicate/tăng version như cập nhật managed entity.

Ví dụ hợp đồng cập nhật có điều kiện bằng SQL có thể cần:

```sql
update inventory_item
set available_quantity = :newQuantity,
    version = version + 1
where id = :id
  and version = :expectedVersion;
```

Ứng dụng phải kiểm tra số hàng ảnh hưởng và quản lý state/cache sau đó. Không sao chép SQL này vào mọi nơi rồi bỏ qua rule nghiệp vụ hoặc transaction.

Nếu writer khác thay quantity mà không đổi version, một entity JPA stale có thể vẫn dùng version cũ để ghi và không phát hiện thay đổi đó. Vì vậy toàn bộ writer vào dữ liệu cần tuân thủ cùng hợp đồng concurrency, hoặc có một giải pháp thống nhất khác.

Sau bulk/native/JDBC, persistence context và cache có thể giữ state cũ. Flush pending changes trước khi cần, rồi refresh/clear/invalidate theo thiết kế. Không tự thêm `@Modifying` vào một query rồi coi mọi vấn đề nhất quán đã được xử lý.

## 14. Schema và dữ liệu hiện hữu

Một bảng PostgreSQL minh họa:

```sql
create table inventory_item (
    id bigint generated by default as identity primary key,
    available_quantity integer not null,
    version bigint not null,
    constraint ck_inventory_item_quantity check (available_quantity >= 0)
);
```

JPA provider quản lý version cho hàng mới qua mapping. Không bắt buộc phải có một database default trùng với giả định của ứng dụng nếu đường insert đã cung cấp giá trị đúng.

Khi thêm version cho bảng cũ:

1. Khảo sát các writer và đường cập nhật đang tồn tại.
2. Thiết kế migration cột/backfill và ràng buộc không null.
3. Phối hợp rollout để writer cũ không âm thầm bỏ qua hợp đồng version.
4. Kiểm thử đọc/ghi dữ liệu cũ và các xung đột sau chuyển đổi.

Chỉ thêm một cột default `0` chưa đủ. Nếu writer cũ tiếp tục sửa field nhưng giữ nguyên version, bảo vệ optimistic locking của writer mới có thể bị vượt qua.

Không cập nhật version hàng loạt trong production chỉ để “đồng bộ số” khi chưa biết các transaction đang giữ revision nào. Version không phải số thứ tự để làm đẹp báo cáo.

## 15. Kiểm thử hai EntityManager đọc cùng revision

Test sau minh họa lịch hai persistence context độc lập. Môi trường cần database/isolation phù hợp để lịch đi tới version check, chẳng hạn PostgreSQL READ_COMMITTED. Nếu chạy với isolation mạnh hơn, có thể gặp lỗi concurrency khác từ database trước khi thấy đúng exception minh họa.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.OptimisticLockException;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class OptimisticVersionIntegrationTest {
    @Autowired
    EntityManagerFactory entityManagerFactory;

    @Test
    void rejectsTheSecondStaleWriter() {
        Long id = createCommittedItem();
        EntityManager first = entityManagerFactory.createEntityManager();
        EntityManager second = entityManagerFactory.createEntityManager();

        try {
            first.getTransaction().begin();
            second.getTransaction().begin();

            InventoryItem a = first.find(InventoryItem.class, id);
            InventoryItem b = second.find(InventoryItem.class, id);
            assertThat(a.getVersion()).isEqualTo(b.getVersion());

            a.reserve(3);
            first.getTransaction().commit();

            b.reserve(4);
            assertThatThrownBy(second::flush)
                    .isInstanceOf(OptimisticLockException.class);
        }
        finally {
            rollbackIfActive(first);
            rollbackIfActive(second);
            first.close();
            second.close();
        }

        EntityManager verification = entityManagerFactory.createEntityManager();
        try {
            InventoryItem loaded = verification.find(InventoryItem.class, id);
            assertThat(loaded.getAvailableQuantity()).isEqualTo(7);
        }
        finally {
            verification.close();
            deleteCommittedItem(id);
        }
    }

    private Long createCommittedItem() {
        EntityManager em = entityManagerFactory.createEntityManager();
        try {
            em.getTransaction().begin();
            InventoryItem item = new InventoryItem(10);
            em.persist(item);
            em.getTransaction().commit();
            return item.getId();
        }
        finally {
            rollbackIfActive(em);
            em.close();
        }
    }

    private void deleteCommittedItem(Long id) {
        EntityManager em = entityManagerFactory.createEntityManager();
        try {
            em.getTransaction().begin();
            InventoryItem item = em.find(InventoryItem.class, id);
            if (item != null) {
                em.remove(item);
            }
            em.getTransaction().commit();
        }
        finally {
            rollbackIfActive(em);
            em.close();
        }
    }

    private static void rollbackIfActive(EntityManager em) {
        if (em.getTransaction().isActive()) {
            em.getTransaction().rollback();
        }
    }
}
```

Test dùng các EntityManager resource-local do test tự quản lý và không đặt transaction test bao quanh. Nó không dùng một managed instance chung giữa hai bên, nên việc version trùng thực sự đến từ hai lần load độc lập.

Trong suite thực tế, quản lý cleanup cho cả tình huống test thất bại trước đoạn verification, ví dụ bằng fixture có teardown độc lập. Test minh họa tập trung vào lịch stale writer; nó không phải một harness stress test hoàn chỉnh.

Nếu muốn kiểm tra translation exception của Spring, gọi service/repository qua proxy trong một test riêng có transaction boundary phù hợp. Raw EntityManager test chủ yếu xác nhận ngữ nghĩa JPA/provider.

## 16. Kiểm thử thật sự đồng thời và hợp đồng API

Lịch test phía trên có thể điều khiển trong một thread vì hai transaction được mở riêng và cùng đọc trước lần commit đầu. Với stress/race test hoặc nhiều loại khóa, nên thêm các worker độc lập, latch/barrier và deadline.

Kiểm tra:

- Hai bên đã đọc cùng revision trước khi cho ghi.
- Không có first-level cache dùng chung giữa thread.
- Pool đủ connection cho lịch thử.
- Có số transaction thành công/thất bại dự kiến.
- State cuối đúng theo các command đã commit.
- Retry không lặp một ý định nghiệp vụ quá số lần cho phép.
- Expected version từ client cũ bị từ chối theo hợp đồng.

Không dùng sleep dài rồi giả định hai thread đã đọc xong. Đồng thời, không assert rằng exception luôn nổ ở cùng một dòng nếu provider/isolation cho phép trì hoãn tới commit.

## 17. Phân biệt conflict bình thường với vấn đề thiết kế

Một số optimistic conflicts là kết quả dự kiến khi có cạnh tranh. Theo dõi tỷ lệ conflict theo use case hoặc entity type có tập giá trị hữu hạn, cùng số lần retry và latency.

Những dấu hiệu cần xem lại:

- Một hàng nóng bị cập nhật rất nhiều lần mỗi giây.
- Transaction giữ entity quá lâu trong khi gọi mạng hoặc chờ người dùng.
- Retry quá nhiều làm tăng tải và tạo thêm conflict.
- Version bị tăng cho nhiều thay đổi không cần cùng một miền cạnh tranh.
- Writer raw SQL không phối hợp cùng version.

Các lựa chọn có thể là transaction ngắn hơn, cập nhật điều kiện, giảm contention, tách mô hình dữ liệu hoặc pessimistic locking ở phạm vi phù hợp. Không chỉ tăng số lần retry để giấu một điểm nghẽn.

## 18. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Hướng xử lý |
|---|---|---|
| Có @Version nên không có giao dịch nào thất bại | Không xử lý conflict hợp lệ | Thiết kế response/retry theo nghiệp vụ |
| Tự tăng version trong setter | Phá hợp đồng provider | Chỉ đọc version; dùng lock mode khi cần tăng chủ đích |
| Save thành công là đã commit | Báo thành công trước lỗi flush/commit | Xử lý ở đúng transaction boundary |
| Bắt conflict rồi tiếp tục context cũ | Transaction/state không còn hợp lệ | Rollback và mở transaction mới nếu retry |
| Server load mới nhất nên phát hiện form cũ | Stale intent của client vẫn ghi đè | Gửi và kiểm tra expected version |
| Một version root bảo vệ mọi entity con | Invariant graph/multi-row có thể sai | Thiết kế aggregate revision/locking rõ |
| Bulk update tự có optimistic check | Writer bỏ qua hoặc không tăng version | Quản lý version và cache cho đường bulk/raw |
| Hai lần find cùng EntityManager là hai bản cạnh tranh | Thực tế cùng một managed instance | Dùng context/transaction độc lập |
| Optimistic nghĩa không có lock DB | Hiểu sai chờ khóa lúc UPDATE | Phân biệt chiến lược ứng dụng với cơ chế ghi DB |
| Version là mã nghiệp vụ liên tục | Phụ thuộc vào chi tiết runtime | Dùng revision cho concurrency, định danh nghiệp vụ riêng |

## 19. Bài thực hành

Với entity tồn kho có version:

1. Persist một hàng và quan sát version được provider quản lý.
2. Load cùng hàng vào hai context độc lập, sửa theo hai command khác nhau.
3. Cho bên đầu commit, xác nhận bên sau không âm thầm ghi đè bản mới.
4. Đọc state cuối bằng context mới và đối chiếu các command đã commit.
5. Thêm retry có giới hạn bên ngoài transactional attempt, đọc lại và kiểm tra nghiệp vụ.
6. Thử request có expectedVersion cũ để phân biệt stale client với race trong transaction.
7. Thử một đường JDBC/bulk trong lab, xác định điều cần bổ sung để bảo toàn version và state/cache.
8. Nêu một rule nhiều hàng mà version của một hàng chưa đủ bảo vệ.

Ghi rõ provider, database, isolation và vị trí phát hiện lỗi. Một exception concurrency đúng có thể là bằng chứng bảo vệ đang hoạt động, nhưng cần được diễn giải cùng kết quả dữ liệu và chính sách retry.

## 20. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Mapping version đúng kiểu, đúng vị trí và để provider quản lý.
- Giải thích SQL khái niệm kiểm tra revision cũ và cập nhật revision mới.
- Dùng transaction để đọc/sửa entity cùng unit of work.
- Xử lý conflict tại API call, flush hoặc commit theo hạ tầng.
- Retry toàn công việc trong transaction mới khi có thể thực hiện lại an toàn.
- Bảo vệ stale client bằng revision trong hợp đồng request khi cần.
- Hiểu giới hạn với quan hệ, invariant nhiều hàng và writer ngoài ORM.
- Kiểm thử hai context độc lập cùng state cuối, không chỉ kiểm tra có annotation.

@Version biến một lần ghi đè bản cũ thành một xung đột có thể phát hiện. Tính đúng đắn của nghiệp vụ còn cần quyết định rõ khi nào từ chối, khi nào đọc lại để thử lại và những writer nào phải cùng tuân thủ hợp đồng revision đó.