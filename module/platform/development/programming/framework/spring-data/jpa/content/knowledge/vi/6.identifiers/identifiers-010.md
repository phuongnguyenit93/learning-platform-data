# Tác động của chiến lược sinh khóa đến nhập dữ liệu theo lô

Một tác vụ nhập vài trăm nghìn bản ghi có thể dùng cùng entity và repository với API thường ngày nhưng lại có đặc điểm hiệu năng rất khác. Ngoài validation, index và transaction, thời điểm lấy được khóa chính quyết định Hibernate có thể giữ nhiều INSERT để gửi theo JDBC batch hay phải thực hiện INSERT sớm cho từng entity.

Vì vậy, thêm `hibernate.jdbc.batch_size` chưa đủ để khẳng định import đã chạy theo lô hiệu quả. Cần đối chiếu chiến lược sinh khóa, cách Spring Data JPA nhận diện entity mới, lịch flush và ranh giới transaction.

Bài học dùng Hibernate ORM 6.x làm provider minh họa và các annotation Jakarta Persistence. Những nhận định về batching của Hibernate không phải lời khẳng định rằng mọi ORM, driver hoặc công cụ nhập SQL đều có cùng giới hạn.

## 1. Phân biệt các nghĩa của “theo lô”

| Khái niệm | Điều được gom hoặc giới hạn | Không tự bảo đảm |
|---|---|---|
| Lô dữ liệu đầu vào | Một nhóm dòng từ file/API | JDBC batch đã được dùng |
| `saveAll` | Một lời gọi repository nhận nhiều entity | Một INSERT nhiều hàng hoặc một lần gửi SQL |
| JDBC batch | Nhiều lần thực thi có cùng dạng PreparedStatement | Transaction đã commit |
| Sequence allocation | Một dải ID được provider cấp phát để dùng dần | INSERT được gom theo đúng kích thước đó |
| Flush window | Số entity trước khi đồng bộ/giải phóng context | Một ranh giới commit |
| Transaction chunk | Nhóm công việc cùng commit/rollback | Mọi chunk của cả file cùng atomic |

Ví dụ một thiết kế có thể dùng:

```text
allocationSize của sequence: 50
JDBC batch size:              50
flush/clear sau:             100 entity
mỗi transaction chunk:     1.000 dòng
```

Bốn số này có thể trùng hoặc khác nhau theo mục tiêu. Không gọi chung tất cả là batch size rồi thay một số và kỳ vọng toàn bộ pipeline tự đồng bộ.

## 2. Vì sao thời điểm biết ID quan trọng?

Một entity mới được ghi thường đi qua:

```text
Tạo entity
  → xác định/lấy ID
  → đưa thao tác INSERT vào lịch thực thi
  → flush và thực thi SQL
  → commit transaction
```

Nếu provider có ID trước INSERT, nó có thể chuẩn bị nhiều entity cùng loại rồi gom những câu lệnh tương thích. Nếu phải INSERT để lấy ID, lịch thực thi của thao tác đó bị ràng buộc với việc thu hồi generated key.

Biết ID không có nghĩa hàng đã tồn tại trong database hoặc transaction đã commit. Với sequence hoặc UUID, ID có thể xuất hiện sớm hơn INSERT. Ngược lại, một ID đã được cấp có thể không bao giờ trở thành một hàng đã commit nếu transaction rollback.

Khóa còn phục vụ liên kết cha–con, identity map và theo dõi entity trong persistence context. Vì thế lựa chọn generator ảnh hưởng cả tổ chức import, không chỉ một câu lệnh lấy số tiếp theo.

## 3. IDENTITY: cần INSERT để nhận khóa

Mapping thường gặp:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Database sinh khóa khi INSERT. Trong đường persist entity thông thường của Hibernate, identity generator làm Hibernate không dùng JDBC insert batching cho các entity insert tương ứng. Bật batch size không loại bỏ giới hạn đó. [Hibernate ORM: batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch)

Hệ quả khi import:

- Mỗi entity insert có thể cần thực thi sớm để nhận generated key.
- Chi phí nhiều lần gửi/thực thi có thể nổi bật khi độ trễ tới database cao.
- Quan hệ cần khóa cha có thể làm luồng tạo đối tượng gắn chặt hơn với INSERT cha.
- Việc dùng `saveAll` không tự biến các insert này thành một JDBC batch.

Không diễn giải thành “database identity không thể nhập theo lô bằng bất kỳ cách nào”. Một công cụ JDBC hoặc cơ chế bulk load riêng có thể có đường thực thi khác và khả năng generated keys khác. Giới hạn đang xét là đường ORM/entity insert của Hibernate trong phạm vi minh họa.

Cũng không suy ra mọi UPDATE trên entity có identity đều không batch. Bài toán ở đây là insert cần sinh ID; các thao tác DML khác có điều kiện riêng.

IDENTITY vẫn có thể là lựa chọn phù hợp cho schema và workload của hệ thống. Nếu import thỉnh thoảng mới chạy, đổi toàn bộ chiến lược khóa chưa chắc là thay đổi hợp lý hơn một đường nhập chuyên dụng.

## 4. SEQUENCE: lấy khóa trước và cấp phát theo dải

Mapping minh họa:

```java
@Id
@GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "import_item_id_gen")
@SequenceGenerator(
        name = "import_item_id_gen",
        sequenceName = "import_item_seq",
        allocationSize = 50)
private Long id;
```

Provider có thể lấy ID trước INSERT. Với cơ chế cấp phát dải phù hợp, nó không cần gọi sequence cho từng entity. Sau đó các INSERT cùng dạng có cơ hội được JDBC batch nếu các điều kiện khác đáp ứng.

`allocationSize=50` nói về cấp phát ID, không nói mỗi INSERT chứa 50 hàng. Một dải ID có thể được sử dụng qua nhiều flush hoặc transaction; chi tiết phụ thuộc generator và vòng đời provider.

Nếu schema do migration quản lý, cấu hình sequence phải khớp cơ chế optimizer của provider. Tài liệu Hibernate minh họa sự phối hợp giữa `allocationSize` và `increment by` của sequence. [Hướng dẫn identifier generation của Hibernate](https://docs.jboss.org/hibernate/orm/7.2/introduction/pdf/Hibernate_Introduction.pdf#page=30)

Ví dụ DDL PostgreSQL cho cấu hình minh họa:

```sql
create sequence import_item_seq
    start with 1
    increment by 50;
```

Không sao chép `allocationSize=50` vào mapping đang dùng sequence `increment by 1` rồi bỏ qua kiểm tra tương thích. Tùy provider/configuration, mismatch có thể gây lỗi validation, hành vi cấp phát khác dự định hoặc rủi ro khi có nhiều writer.

Database sequence cache và allocation ở phía Hibernate là hai lớp riêng. Thay cache database không tự thay JDBC batch size; thay allocation cũng không tự commit theo từng dải.

## 5. UUID và khóa gán trước: không cần chờ INSERT để biết ID

Với Jakarta Persistence 3.1 trở lên và provider hỗ trợ tương ứng:

```java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private java.util.UUID id;
```

Một lựa chọn khác là ứng dụng gán UUID trước khi persist:

```java
@Id
private java.util.UUID id;
```

Ở lựa chọn thứ hai, ứng dụng phải cung cấp ID hợp lệ và quản lý việc nhận diện entity mới. Không dùng đồng thời hai cách như thể chúng có cùng nơi sở hữu việc sinh ID.

Các chiến lược chuẩn và ý nghĩa của `IDENTITY`, `SEQUENCE`, `TABLE`, `UUID`, `AUTO` được định nghĩa trong Jakarta Persistence; hành vi tối ưu chi tiết do provider thực hiện. [API GenerationType](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/GenerationType.html)

Khóa biết trước có các lợi ích tiềm năng:

- Tạo liên kết hoặc mapping nguồn→đích trước khi gửi INSERT.
- Không có lượt gọi database riêng chỉ để lấy UUID.
- Cho phép gom insert khi provider, statement và driver hỗ trợ.

Nhưng nó không miễn phí:

- UUID có kích thước và ảnh hưởng tới index khác khóa số nhỏ.
- UUID ngẫu nhiên có thể tạo locality kém hơn trong một số cấu trúc index/workload.
- Tạo UUID không tự bảo đảm retry import có tính idempotent.
- Gán ID trước có thể làm `save` đi vào nhánh `merge` nếu nhận diện entity mới chưa phù hợp.

Không khẳng định một loại UUID hoặc khóa số luôn nhanh nhất. Đo cả chi phí INSERT, kích thước index và truy vấn sau import trên database đích.

## 6. TABLE và AUTO cần được quan sát cụ thể

### TABLE

`GenerationType.TABLE` dùng bảng cấp phát khóa. Việc lấy/cập nhật giá trị generator có thể tạo thêm thao tác và cạnh tranh khi nhiều worker cùng xin khóa.

Allocation theo dải có thể giảm tần suất truy cập bảng generator nhưng không xóa mọi chi phí khóa/transaction của cơ chế đó. Khi tăng số importer đồng thời, theo dõi thời gian chờ ở bảng cấp phát thay vì chỉ tăng connection pool.

### AUTO

`AUTO` cho provider chọn cơ chế dựa trên kiểu ID và khả năng database. Không coi nó là một cam kết “sẽ dùng sequence có pooling”.

Nếu hiệu năng import phụ thuộc generator cụ thể, hãy đọc mapping đã có hiệu lực, DDL và SQL thực tế. Khi cần hợp đồng triển khai ổn định, cấu hình tường minh phù hợp với database/provider mà hệ thống đã chọn.

## 7. Bẫy saveAll khi dữ liệu có ID sẵn

Spring Data JPA dùng nhận diện trạng thái để chọn `persist` hoặc `merge`. Theo cơ chế mặc định của JPA module, nó ưu tiên một version property không phải primitive, rồi xét ID nếu không có version phù hợp. Với ID gán sẵn và không có version hỗ trợ nhận diện mới, entity có thể bị xem là không mới. [Spring Data JPA: persisting entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

Ví dụ:

```java
Customer customer = new Customer(externalId, name);
repository.save(customer);
```

Nếu `externalId` không null, lời gọi có thể dùng `merge` thay vì `persist`. Tùy mapping/provider, điều đó có thể kéo theo đọc dữ liệu, sao chép trạng thái hoặc lỗi khi trạng thái bị nhận diện không phù hợp.

`merge` không phải một upsert nguyên tử của database. Nó cũng không biến một bản ghi nguồn thành “chắc chắn insert” chỉ vì người viết import biết hàng đó chưa tồn tại.

Các phương án cần cân nhắc:

| Tình huống | Hướng phù hợp |
|---|---|
| Chắc chắn entity mới và có ranh giới transaction rõ | Dùng `EntityManager.persist` trong đường ghi chuyên dụng |
| Entity dùng ID gán trước và repository cần nhận diện mới | Thiết kế `Persistable.isNew()` đúng lifecycle |
| Entity có optimistic locking phù hợp | Một `@Version` dạng wrapper có thể tham gia nhận diện theo cơ chế mặc định |
| Dữ liệu vừa thêm mới vừa cập nhật | Tách bước phân loại hoặc chọn cơ chế upsert có hợp đồng riêng |

Đừng thêm một version field giả hoặc trả `isNew=true` cho mọi đối tượng chỉ để làm import nhanh. Điều đó có thể làm sai cập nhật, duplicate key hoặc hành vi sau load/rollback.

Nếu sử dụng `Persistable`, kiểm tra các trạng thái tạo mới, đã persist, load lại, detached và retry. Cờ trong bộ nhớ không phải bằng chứng transaction trước đã commit.

## 8. Cấu hình JDBC batching và giữ cơ hội gom statement

Ví dụ cấu hình Hibernate qua Spring Boot:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
```

`batch_size` là giới hạn số lần thực thi tương thích trong JDBC batch. `order_inserts` có thể tăng cơ hội gom insert nhưng cũng có chi phí sắp xếp; cần đo với graph và tải thực tế.

Các điều kiện ảnh hưởng:

- Generator có cho phép insert batching ở đường ORM đang dùng không?
- Các câu INSERT có cùng dạng SQL để dùng cùng prepared statement không?
- Có nhiều loại entity hoặc secondary table làm phân tán batch không?
- Có flush sớm hoặc truy vấn xen giữa buộc lịch insert bị đẩy đi không?
- Driver và cấu hình transport có thực thi batch hiệu quả không?

JDBC batch không nhất thiết xuất hiện trong log dưới dạng một câu `INSERT ... VALUES (...), (...)`. Driver có thể dùng một giao thức hoặc cách rewrite riêng. Nhìn thấy nhiều dòng SQL INSERT giống nhau trong log chưa đủ để kết luận batching không hoạt động.

Ngược lại, chỉ nhìn cấu hình `batch_size=50` chưa đủ để kết luận đã có các lần `executeBatch` thật sự.

## 9. Ví dụ entity dùng sequence cho import

```java
package com.example.importing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(
        name = "import_item",
        uniqueConstraints = @UniqueConstraint(
                name = "uk_import_item_external_code",
                columnNames = "external_code"))
public class ImportItem {
    @Id
    @GeneratedValue(
            strategy = GenerationType.SEQUENCE,
            generator = "import_item_id_gen")
    @SequenceGenerator(
            name = "import_item_id_gen",
            sequenceName = "import_item_seq",
            allocationSize = 50)
    private Long id;

    @Column(name = "external_code", nullable = false, length = 80)
    private String externalCode;

    @Column(name = "label", nullable = false, length = 200)
    private String label;

    protected ImportItem() {
    }

    public ImportItem(String externalCode, String label) {
        this.externalCode = externalCode;
        this.label = label;
    }

    public Long getId() {
        return id;
    }
}
```

DDL PostgreSQL tương ứng cho môi trường minh họa:

```sql
create sequence import_item_seq start with 1 increment by 50;

create table import_item (
    id bigint primary key,
    external_code varchar(80) not null,
    label varchar(200) not null,
    constraint uk_import_item_external_code unique (external_code)
);
```

Unique constraint trên `external_code` bảo vệ một phần quy tắc không trùng mã nguồn. Nó không tự chọn chính sách khi chạy lại: bỏ qua, cập nhật, báo lỗi hay khôi phục từ checkpoint vẫn là quyết định của tác vụ nhập.

Không gán thủ công ID vào entity dùng generator chỉ để tái hiện ID nguồn. Nếu cần giữ liên hệ với hệ thống nguồn, lưu external key riêng như ví dụ hoặc thiết kế mapping nguồn→đích có chủ đích.

## 10. Ghi một chunk và kiểm soát persistence context

Ví dụ record dữ liệu đầu vào:

```java
public record ImportRow(String externalCode, String label) {
}
```

Writer minh họa:

```java
import java.util.List;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ImportItemWriter {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void writeChunk(List<ImportRow> rows) {
        int pending = 0;

        for (ImportRow row : rows) {
            entityManager.persist(
                    new ImportItem(row.externalCode(), row.label()));
            pending++;

            if (pending == 100) {
                entityManager.flush();
                entityManager.clear();
                pending = 0;
            }
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

Điều kiện sử dụng ví dụ:

- Caller truyền một chunk có kích thước hữu hạn, chẳng hạn `1.000` dòng.
- Caller ở bean khác gọi qua Spring proxy để `@Transactional` có hiệu lực.
- Caller không vô tình bọc toàn bộ file trong một outer transaction khiến các lần gọi cùng tham gia một transaction lớn.
- Dữ liệu được kiểm tra và chính sách lỗi được thiết kế trước khi coi writer này là importer hoàn chỉnh.

`flush` gửi các thay đổi đang chờ theo cơ chế provider; `clear` detach các entity để hạn chế bộ nhớ persistence context. Chúng không commit transaction. Nếu một dòng sau đó làm transaction thất bại, những INSERT đã flush trong chunk vẫn có thể bị rollback cùng chunk.

Không gọi `clear` trước `flush` rồi kỳ vọng các entity pending sẽ tự được ghi. Sau clear, cũng không giữ giả định các đối tượng trước đó còn managed để tiếp tục cập nhật mà không có bước xử lý phù hợp.

Ví dụ không có quan hệ cha–con. Với graph có quan hệ, clear còn ảnh hưởng reference và cascade; cần thiết kế ranh giới graph/aggregate trước khi sao chép lịch flush này.

## 11. Đừng flush từng dòng hoặc giữ toàn bộ file trong bộ nhớ

Mẫu sau dễ làm giảm cơ hội batching:

```java
for (ImportItem item : items) {
    repository.saveAndFlush(item);
}
```

Mỗi vòng lặp yêu cầu flush ngay. Dù ID đã biết trước và batch được bật, window chỉ có một vài thao tác tương thích thì lợi ích gom statement có thể rất thấp.

Ở chiều ngược lại, đọc cả file thành hàng triệu entity rồi gọi `saveAll` một lần có thể làm tăng:

- Bộ nhớ của danh sách đầu vào và kết quả.
- Số entity/snapshot trong persistence context.
- Thời gian giữ transaction, connection và tài nguyên database.
- Chi phí rollback khi lỗi xuất hiện gần cuối.

Dùng parser/reader và các chunk hữu hạn. Nếu cần lưu kết quả mapping ID, cân nhắc nơi lưu bền vững thay vì giữ một map khổng lồ trong RAM suốt job.

Flush/clear xử lý bộ nhớ context, nhưng không giải phóng danh sách mà caller vẫn giữ và không rút ngắn một transaction đang bao quanh toàn file.

## 12. Quan hệ cha–con và khóa được cấp sớm

Nếu phải nhập đơn hàng cùng dòng hàng, ID cha được biết trước giúp xây reference mà không cần một INSERT identity chỉ để lấy số. Tuy nhiên, điều đó chưa đủ để đảm bảo mọi câu lệnh có thể được gửi đồng loạt.

Cần kiểm tra:

- Thứ tự INSERT có thỏa foreign key không?
- Có cascade phù hợp cho graph mới không?
- ID con cũng có generator gây INSERT sớm không?
- Mỗi loại entity tạo bao nhiêu dạng SQL?
- Flush/clear có cắt ngang một aggregate cần được giữ cùng context không?

Không tự tắt foreign key để làm benchmark nhanh hơn rồi dùng kết quả đó làm đại diện production. Index, constraint và trigger là một phần chi phí và tính đúng đắn của schema thực.

Khóa biết trước cũng không có nghĩa đối tượng cha đã được persist. Một reference tới entity transient chưa được xử lý đúng có thể gây lỗi, dù field ID của nó không null.

## 13. Ước lượng để hiểu, đo để kết luận

Giả sử nhập `10.000` entity một bảng, mọi INSERT cùng dạng, không có flush ngoài dự kiến và batch size `50`.

| Phương án minh họa | Lấy ID | Cơ hội gom INSERT |
|---|---|---|
| Hibernate IDENTITY | INSERT để nhận khóa từng entity | Không dùng JDBC insert batching cho đường này |
| SEQUENCE, allocation 1 | Có thể cần nhiều lần lấy sequence | Có cơ hội batch INSERT, nhưng còn chi phí lấy ID |
| SEQUENCE, allocation 50 | Số lần lấy dải giảm đáng kể | Khoảng 200 batch đầy trong mô hình lý tưởng |
| UUID tạo trước | Không cần sequence round trip | Có cơ hội batch, còn chi phí sinh UUID/index |

Với allocation `50`, số lần cấp dải có thể xấp xỉ theo `N/50`, nhưng khởi tạo optimizer, dải còn lại, session factory, nhiều instance và restart ảnh hưởng con số thực. Không dùng công thức này làm assertion tuyệt đối về số câu sequence phải thấy.

Tương tự, “200 batch” là mô hình chia `10.000/50` trong điều kiện lý tưởng, không phải lời hứa về số round trip chính xác của mọi driver.

Chi phí cuối cùng còn gồm:

```text
parse/validate
+ nhận diện trạng thái entity
+ cấp phát ID
+ thực thi INSERT/batch
+ index/constraint/trigger
+ flush/dirty checking
+ commit và I/O database
```

Tối ưu sinh khóa không sửa được mọi bottleneck trong danh sách này.

## 14. Benchmark công bằng

Khi so sánh generator, giữ các điều kiện có liên quan nhất quán:

1. Database, driver, độ trễ mạng và cấu hình pool.
2. Số dòng, độ rộng bản ghi và dữ liệu đầu vào.
3. Index, foreign key, trigger và rule validation.
4. Transaction chunk, flush window và JDBC batch size.
5. Mức đồng thời của importer và tải khác trên database.
6. Điều kiện cache/warm-up và độ lớn bảng/index đã có.

Đo ít nhất:

- Dòng/giây và tổng thời gian.
- Thời gian cấp ID, số lần thực thi batch và kích thước batch quan sát được.
- Số prepared statement, flush, transaction/commit.
- Bộ nhớ, GC và lượng entity đang managed.
- CPU/I/O database, chờ khóa và lỗi constraint.
- Kết quả dữ liệu sau commit, retry và rollback.

SQL log hữu ích để hiểu hành vi nhưng không phải công cụ duy nhất để đếm network calls. Dùng thống kê Hibernate cùng instrumentation JDBC/database phù hợp nếu cần xác minh `executeBatch`; tránh log toàn bộ dữ liệu nhạy cảm hoặc để log chi tiết làm méo benchmark.

`prepareStatementCount` không đồng nghĩa trực tiếp với số batch hay số round trip. Chọn chỉ số đúng với giả thuyết cần kiểm tra.

## 15. Rollback, khoảng trống ID và retry

Sequence, identity hoặc cơ chế cấp dải có thể để lại khoảng trống ID khi rollback, cấp phát chưa dùng hết hoặc restart. Không dùng tính liên tục của khóa kỹ thuật làm tiêu chí import đúng.

Không lấy `max(id)` trừ `min(id)` để suy ra số hàng đã nhập. Đếm dữ liệu theo job/business key hoặc kiểm tra bảng kết quả theo phạm vi đã xác định.

Với retry:

- UUID mới mỗi lần retry không tự ngăn tạo trùng nghiệp vụ.
- ID sequence khác sau rollback không tự xác định dòng nguồn đã được xử lý chưa.
- Chunk đã commit trước đó vẫn tồn tại nếu chunk sau thất bại.
- Cần checkpoint và idempotency theo external key hoặc định danh job phù hợp.

Nếu nhập các ID lịch sử trực tiếp vào một schema đang dùng sequence, phải đồng bộ lại generator theo kế hoạch và xét các writer/dải đã cấp còn tồn tại. Không áp một lệnh “đặt sequence bằng max ID + 1” trong lúc hệ thống vẫn ghi rồi kỳ vọng luôn an toàn với mọi optimizer.

Thay đổi allocation hoặc generator cũng cần đánh giá các instance đang chạy. Một rollout có nhiều cơ chế cấp khóa không tương thích có thể tạo lỗi khó phát hiện hơn một chậm trễ benchmark.

## 16. Khi nào nên chọn đường nhập chuyên dụng?

Nếu import chủ yếu chép dữ liệu phẳng số lượng rất lớn và không cần đầy đủ lifecycle/cascade của entity, có thể đánh giá:

- JDBC batch với quản lý transaction rõ ràng.
- Staging table và bước kiểm tra/chuyển dữ liệu.
- Công cụ bulk load đặc thù database.
- Upsert có hợp đồng rõ nếu dữ liệu vừa thêm vừa cập nhật.

Những đường này có thể giảm overhead ORM nhưng cũng không tự thực hiện entity callbacks, auditing hoặc rule nằm trong mã ứng dụng theo cùng cách. Cần chủ động giữ các đảm bảo nghiệp vụ cần thiết.

Không đổi primary key của toàn hệ thống chỉ vì một tác vụ ETL có đường ghi khác phù hợp hơn. Cũng không bỏ qua ORM nếu import thực sự cần xử lý graph và lifecycle của domain. Chọn theo tổng chi phí cùng yêu cầu tính đúng đắn.

## 17. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Cách xử lý |
|---|---|---|
| Bật batch size là đủ | IDENTITY insert vẫn không batch theo đường Hibernate đang dùng | Kiểm tra generator và execution thực tế |
| `saveAll` là một INSERT nhiều hàng | Đánh giá sai số lần thực thi | Phân biệt repository loop, JDBC batch và SQL bulk |
| Allocation size chính là transaction chunk | Tuning không đúng lớp | Đặt và đo từng thông số độc lập |
| ID gán sẵn luôn được xem là mới | Có thể đi nhánh merge và phát sinh chi phí/hành vi khác | Thiết kế new detection hoặc dùng persist cho luồng insert-only |
| Flush nghĩa là commit | Retry/rollback làm kết quả khác dự kiến | Xác định ranh giới transaction thật |
| Clear context giải phóng mọi bộ nhớ | Caller vẫn giữ list/map lớn | Thiết kế reader và kết quả theo chunk |
| Hai phía sequence không khớp | Validation hoặc cấp khóa có vấn đề | Đồng bộ mapping, DDL và optimizer |
| ID phải liên tục không có lỗ | Suy ra sai số hàng hoặc lỗi dữ liệu | Dùng count/business key/job state |
| Chỉ đo SQL log | Không biết batch/driver/network thực hiện thế nào | Kết hợp thống kê đúng lớp và kết quả DB |
| Mọi import nên dùng cùng generator | Bỏ qua schema, index và hệ sinh thái writer | Đánh giá toàn workload cùng pipeline |

## 18. Bài thực hành

Trong một môi trường thử nghiệm tách biệt:

1. Tạo hai bảng/entity có dữ liệu tương đương, một dùng IDENTITY và một dùng SEQUENCE theo schema đích hỗ trợ.
2. Nhập cùng số dòng với batch size `50`, flush window `100` và transaction chunk đã xác định.
3. Xác nhận batch thực tế, số lần cấp ID, thời gian và bộ nhớ; không chỉ đọc annotation.
4. Thử sequence allocation `1` rồi một cấu hình pooling tương thích, giữ các biến khác không đổi.
5. Tạo một trường hợp ID gán trước qua `saveAll`, đối chiếu nhánh nhận diện entity mới với đường `persist` insert-only.
6. Gây lỗi constraint ở một chunk lab và kiểm tra hàng đã commit, hàng rollback cùng trạng thái retry.
7. Đánh giá việc tăng số worker có làm tranh chấp generator hoặc database tăng lên không.
8. Viết khuyến nghị theo kết quả, kèm giới hạn của benchmark và tác động nếu đổi schema.

Không cần và không nên chạy benchmark này trên dữ liệu production để “thử nhanh”. Kết quả lab cần giữ các đặc điểm schema/tải quan trọng nhưng có dữ liệu và quyền kiểm soát riêng.

## 19. Tiêu chí hoàn thành

Sau bài học, cần giải thích và thực hiện được:

- Liên hệ thời điểm có ID với cơ hội gom INSERT.
- Hiểu giới hạn identity insert batching của Hibernate mà không suy rộng sang mọi công cụ SQL.
- Phân biệt sequence allocation, JDBC batch, flush window và transaction chunk.
- Đồng bộ generator mapping với schema và các writer khác.
- Nhận diện bẫy persist/merge khi import khóa gán trước.
- Kiểm soát persistence context và transaction cho dữ liệu lớn.
- Thiết kế retry theo business key/checkpoint, chấp nhận khoảng trống khóa kỹ thuật.
- Chọn một đường nhập phù hợp dựa trên bằng chứng đo và yêu cầu nghiệp vụ.

Chiến lược khóa định hình cách ORM có thể sắp lịch ghi dữ liệu, nhưng hiệu năng import còn phụ thuộc nhiều lớp. Thiết kế tốt phối hợp generator, batching, transaction và khả năng chạy lại để vừa nhập nhanh vừa giữ kết quả đúng khi có lỗi giữa chừng.