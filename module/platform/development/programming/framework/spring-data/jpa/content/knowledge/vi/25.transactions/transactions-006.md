# Isolation, hiện tượng đọc dữ liệu và khả năng hỗ trợ của cơ sở dữ liệu

Hai request cùng chạy đúng mã Java vẫn có thể đưa ra quyết định từ những phiên bản dữ liệu khác nhau. Transaction isolation quy định những tương tác mà cơ sở dữ liệu cho phép giữa các giao dịch đồng thời; nó không được quyết định chỉ bởi việc đã gắn `@Transactional`.

Trong Spring Data JPA, annotation cấu hình ý định giao dịch. Hành vi thực tế còn phụ thuộc transaction manager, JPA provider, JDBC driver, database và loại câu lệnh đang thực hiện. Persistence context của JPA cũng có thể giữ lại entity cũ, khiến quan sát ở Java khác với lần đọc mới tại database.

Bài học phân biệt các hiện tượng đọc, giới hạn của bảng isolation lý thuyết và cách kiểm chứng trên database đích. Các ví dụ SQL có thể chạy được được ghi rõ là PostgreSQL; chúng dùng dữ liệu lab, không thao tác dữ liệu vận hành.

## 1. Isolation trả lời câu hỏi nào?

Giả sử transaction T1 đọc tồn kho, còn T2 thay đổi nó trong lúc T1 chưa kết thúc. Những câu hỏi cần đặt ra:

- T1 có được thấy thay đổi T2 chưa commit không?
- Hai lần SELECT trong T1 có thể thấy giá trị khác nhau không?
- Cùng một điều kiện tìm kiếm có thể trả thêm hoặc bớt hàng không?
- Hai giao dịch đều commit có thể làm sai một invariant dù từng giao dịch đọc dữ liệu nhất quán không?

Isolation không đồng nghĩa:

- Transaction càng dài càng an toàn.
- Có annotation là mọi request chạy lần lượt.
- Read-only là một snapshot bất biến.
- Một entity Java không đổi thì database cũng không đổi.
- Mọi lỗi đồng thời sẽ biến thành chờ khóa thay vì exception.

Cần mô tả invariant nghiệp vụ trước, rồi chọn cơ chế đủ để bảo vệ nó.

## 2. Dirty read: đọc dữ liệu chưa commit

Dữ liệu ban đầu là số dư `100`:

| Bước | T1 | T2 |
|---:|---|---|
| 1 | | UPDATE số dư thành 50, chưa commit |
| 2 | Đọc thấy 50 nếu dirty read được cho phép | |
| 3 | | ROLLBACK, số dư quay lại 100 |

T1 đã dùng một giá trị chưa từng trở thành kết quả commit của T2. Nếu gửi quyết định hoặc tính toán ra ngoài từ giá trị đó, rollback của T2 không thu hồi được tác động bên ngoài T1 đã tạo.

Dirty read khác việc một giao dịch thấy chính thay đổi chưa commit của nó. Việc đọc lại dữ liệu mà chính transaction vừa ghi là hành vi bình thường trong nhiều mô hình isolation.

Không giả định có thể tái hiện dirty read bằng `READ_UNCOMMITTED` trên mọi database. Một engine có thể ánh xạ mức được yêu cầu sang mức bảo vệ mạnh hơn.

## 3. Non-repeatable read: cùng hàng, giá trị đã commit thay đổi

| Bước | T1 | T2 |
|---:|---|---|
| 1 | SELECT số dư = 100 | |
| 2 | | UPDATE số dư = 120, COMMIT |
| 3 | SELECT lại, thấy 120 | |

T1 không đọc dữ liệu bẩn: cả hai lần đều có thể là dữ liệu committed. Vấn đề là hai câu lệnh của cùng transaction không có cùng một góc nhìn về hàng đó.

Một trường hợp tương tự là hàng đã đọc bị transaction khác xóa và commit trước lần đọc tiếp theo.

Điều này có thể được chấp nhận ở một API chỉ cần thông tin mới nhất cho mỗi statement. Nhưng một báo cáo nhiều bước có thể cần cùng một snapshot để tránh ghép các phần không cùng thời điểm.

## 4. Phantom read: tập hàng theo điều kiện thay đổi

Giả sử T1 đếm các đăng ký của khóa học 10:

| Bước | T1 | T2 |
|---:|---|---|
| 1 | COUNT với course_id=10 được 5 | |
| 2 | | INSERT một đăng ký phù hợp, COMMIT |
| 3 | COUNT lại được 6 | |

Tập hàng thỏa predicate đã thay đổi. Khác non-repeatable read thường được minh họa bằng giá trị của cùng một hàng, phantom liên quan tới phạm vi điều kiện/tập kết quả.

Một UPDATE làm một hàng đi vào hoặc ra khỏi predicate cũng có thể làm tập kết quả thay đổi. Không chỉ tìm INSERT khi điều tra một hiện tượng như vậy.

Khóa một vài hàng hiện có chưa chắc khóa được “khoảng chưa có hàng” hoặc mọi hàng có thể thỏa predicate trong tương lai. Cơ chế range/predicate locking hoặc snapshot của engine quyết định phần bảo vệ tương ứng.

## 5. Bảng lý thuyết là mức bảo đảm tối thiểu, không phải mọi implementation

Bảng thường dùng để học các mức ANSI/SQL:

| Mức isolation | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ_UNCOMMITTED | Có thể | Có thể | Có thể |
| READ_COMMITTED | Không cho phép | Có thể | Có thể |
| REPEATABLE_READ | Không cho phép | Không cho phép | Có thể theo mô hình chuẩn |
| SERIALIZABLE | Không cho phép | Không cho phép | Không cho phép theo ngữ nghĩa serializable |

“Có thể” không có nghĩa mọi lịch chạy đều tạo ra hiện tượng đó. Nó cũng không có nghĩa một engine bắt buộc phải cho phép hiện tượng: implementation có thể bảo vệ mạnh hơn.

Serializable về ý nghĩa mong muốn là kết quả các giao dịch commit tương đương một thứ tự thực thi tuần tự nào đó. Điều này không yêu cầu mọi transaction thật sự chạy từng cái một; engine có thể dùng khóa, snapshot, phát hiện xung đột và hủy một giao dịch khi cần. [Isolation và serialization anomalies](https://www.postgresql.org/docs/17/transaction-iso.html)

Ba hiện tượng đọc cũng chưa mô tả hết những lỗi khi đọc rồi ghi. Cần xét lost update, write skew và invariant nghiệp vụ cụ thể.

## 6. Lost update không chỉ là một hiện tượng đọc

Giả sử hai giao dịch cùng đọc giá trị `100` rồi tính ở phía ứng dụng:

```text
T1 muốn giảm 10 → tính 90
T2 muốn giảm 20 → tính 80
```

Nếu sau đó mỗi bên ghi một hằng số từ bản đọc cũ và cả hai được phép commit, kết quả có thể là `80` thay vì `70`.

Không suy ra mọi READ_COMMITTED hay REPEATABLE_READ trên mọi engine có cùng hành vi khi hai bên cùng UPDATE. Một số implementation chặn, một số phát hiện xung đột hoặc abort, một số cần thêm cơ chế ứng dụng để tránh ghi đè state cũ.

Các cách bảo vệ tùy use case:

- `@Version` để phát hiện xung đột cập nhật entity.
- Pessimistic lock trước khi tính và ghi khi phù hợp.
- Câu UPDATE nguyên tử theo đại lượng hiện tại, kèm điều kiện nghiệp vụ.
- Constraint hoặc mô hình dữ liệu diễn tả invariant tốt hơn.

Ví dụ SQL có ý nghĩa khác với đọc quantity rồi ghi lại một hằng số:

```sql
update inventory_item
set available_quantity = available_quantity - :quantity
where sku = :sku
  and available_quantity >= :quantity;
```

Cần kiểm tra số hàng ảnh hưởng và chính sách khi không đủ tồn kho. Tính atomic của câu lệnh và DB constraint là phần quan trọng; một bước SELECT trước đó không tự loại trừ race.

## 7. Write skew: snapshot ổn định vẫn có thể chưa đủ

Quy tắc: luôn phải có ít nhất một người trực. Ban đầu A và B đều đang trực.

| Bước | T1 | T2 |
|---:|---|---|
| 1 | Đếm thấy 2 người trực | |
| 2 | | Đếm thấy 2 người trực |
| 3 | Tắt trực cho A | |
| 4 | | Tắt trực cho B |
| 5 | Commit nếu cơ chế đang dùng cho phép | Commit nếu cơ chế đang dùng cho phép |

Mỗi transaction dựa trên một snapshot hợp lý riêng. Vì sửa hai hàng khác nhau, version trên từng hàng không nhất thiết tạo ra xung đột trực tiếp. Kết quả cuối có thể vi phạm quy tắc chung.

Đây là lý do không thể kết luận “không có phantom trong phép thử nên mọi quyết định đọc-rồi-ghi đã an toàn”. Tính nhất quán nhiều hàng cần cơ chế bảo vệ chính invariant đó.

Các hướng có thể đánh giá:

- Một giao dịch có bảo đảm serializable phù hợp và retry toàn unit of work khi bị abort.
- Khóa một tài nguyên chung đại diện cho nhóm/quy tắc.
- Thiết kế lại dữ liệu/constraint hoặc cập nhật điều kiện theo một điểm điều phối chung.

Chọn theo database và workload. Không chỉ tăng một enum isolation rồi bỏ kiểm thử lịch ghi đồng thời.

## 8. PostgreSQL: RU giống RC, RR mạnh hơn bảng phantom đơn giản

Với PostgreSQL 17 theo tài liệu:

- READ_UNCOMMITTED hành xử như READ_COMMITTED.
- READ_COMMITTED đọc snapshot theo statement cho SELECT thông thường.
- REPEATABLE_READ giữ góc nhìn snapshot phù hợp trong transaction và không cho phantom read theo implementation này.
- REPEATABLE_READ vẫn có thể có serialization anomaly.
- SERIALIZABLE dùng cơ chế phát hiện để bảo vệ serializability và có thể yêu cầu retry khi transaction bị hủy do xung đột.

Đây là khác biệt thực tế với bảng ba hiện tượng thường học. [PostgreSQL transaction isolation](https://www.postgresql.org/docs/17/transaction-iso.html)

Không diễn giải “RR không có phantom” thành “RR đã là Serializable”. Hai mức vẫn khác nhau về những lịch đọc/ghi mà chúng chấp nhận.

Snapshot cũng không bao phủ mọi tài nguyên bên ngoài database. Gọi HTTP hai lần trong transaction không có bảo đảm nhận cùng dữ liệu chỉ vì JDBC transaction là repeatable read.

## 9. MySQL InnoDB: phân biệt consistent read với locking read

Tài liệu MySQL 8.4 cho biết InnoDB hỗ trợ bốn mức và mặc định là REPEATABLE_READ. Với plain consistent SELECT ở RR, các lần đọc dựa trên snapshot được thiết lập bởi lần consistent read đầu tiên. Ở READ_COMMITTED, mỗi consistent read có snapshot mới. [InnoDB transaction isolation levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)

Nhưng `SELECT ... FOR UPDATE`, các dạng locking read và DML có quy tắc đọc/khóa khác plain SELECT. Index, điều kiện tìm kiếm theo unique key hay range ảnh hưởng phạm vi record/gap/next-key locks.

Vì vậy một phép thử dùng toàn SELECT thường không đủ để suy ra hành vi của use case có `FOR UPDATE` hoặc UPDATE. Không ghép tất cả thành câu “mọi truy vấn trong RR luôn thấy đúng cùng một ảnh” mà bỏ qua loại statement.

Ghi lại engine của bảng, index và câu SQL thật. Một cấu hình mang nhãn MySQL nhưng dùng thành phần lưu trữ hoặc topology khác có thể cần giả định khác với ví dụ InnoDB.

## 10. SQL Server và Oracle không giống PostgreSQL chỉ vì cùng tên mức

### SQL Server

SQL Server cung cấp bốn mức quen thuộc cùng khả năng SNAPSHOT. READ_COMMITTED có thể dùng cơ chế khóa hoặc row versioning tùy cấu hình `READ_COMMITTED_SNAPSHOT`; REPEATABLE_READ và SERIALIZABLE cũng có phạm vi khóa khác nhau. [SET TRANSACTION ISOLATION LEVEL](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql?view=sql-server-ver17)

Không đồng nhất:

```text
READ_COMMITTED dùng row versioning theo statement
```

với:

```text
SNAPSHOT cho góc nhìn transaction tương ứng
```

Spring `Isolation` không có một enum portable tên SNAPSHOT cho mọi database. Dùng khả năng đặc thù cần cấu hình và kiểm thử theo SQL Server/driver đang triển khai.

### Oracle Database

Tài liệu Oracle Database 19c mô tả READ_COMMITTED mặc định, SERIALIZABLE và chế độ READ_ONLY; nó không cung cấp bốn lựa chọn như một phép ánh xạ một-một từ enum Spring. Các query READ_COMMITTED có statement-level consistency, còn những mode phù hợp khác có transaction-level view. [Oracle data concurrency and consistency](https://docs.oracle.com/en/database/oracle/oracle-database/19/cncpt/data-concurrency-and-consistency.html)

Không yêu cầu REPEATABLE_READ trên Oracle rồi coi một lần khởi động không lỗi là đã có đúng hợp đồng mong muốn. Phải xác minh driver/manager phản ứng thế nào và use case thực sự cần guarantee gì.

Mô tả snapshot và khả năng báo xung đột trên hàng cũng chưa đủ để suy ra mọi invariant nhiều hàng đều được bảo vệ theo cùng cách trên mọi engine. Giữ bài kiểm tra write skew theo rule thực tế khi đánh giá mức isolation có cùng tên.

## 11. Bảng lựa chọn triển khai để bắt đầu kiểm tra

| Hệ thống minh họa | Điểm cần nhớ | Thứ cần ghi lại khi test |
|---|---|---|
| PostgreSQL | RU ánh xạ RC; RR không có phantom nhưng còn serialization anomaly | Mức thật, statement thường/locking, lỗi serialization |
| MySQL InnoDB | Consistent read và locking read khác nhau | Engine, index, snapshot/locking statements |
| SQL Server | RC phụ thuộc cấu hình row versioning; có SNAPSHOT riêng | Database options, mức thật, khóa/range và row versioning |
| Oracle | Không ánh xạ đủ bốn mức phổ biến một-một | Mode hỗ trợ, driver behavior, snapshot và conflict handling |

Bảng là điểm khởi đầu, không thay tài liệu phiên bản hay một benchmark. Mức mặc định cũng có thể đã được thay ở server, session hoặc connection pool của môi trường.

## 12. Cấu hình isolation ở ranh giới service

Ví dụ ý định đọc nhiều phần báo cáo trong cùng transaction trên database hỗ trợ mức yêu cầu:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseReportService {
    private final EnrollmentRepository enrollments;
    private final PaymentRepository payments;

    public CourseReportService(
            EnrollmentRepository enrollments,
            PaymentRepository payments) {
        this.enrollments = enrollments;
        this.payments = payments;
    }

    @Transactional(isolation = Isolation.REPEATABLE_READ, readOnly = true)
    public CourseReport summarize(Long courseId) {
        long enrollmentCount = enrollments.countByCourseId(courseId);
        java.math.BigDecimal paidTotal = payments.totalPaidForCourse(courseId);
        return new CourseReport(enrollmentCount, paidTotal);
    }
}
```

Đoạn trích giả định hai repository cùng database/transaction và record `CourseReport` cùng các query đã được định nghĩa trong dự án. Nó minh họa nơi đặt ranh giới, không phải một bộ persistence hoàn chỉnh.

`readOnly=true` là một khai báo/hint phục vụ transaction và tối ưu theo hạ tầng; nó không tự nâng isolation. `Isolation.DEFAULT` cũng không đồng nghĩa chắc chắn READ_COMMITTED, mà sử dụng đặc tính mặc định của hệ thống transaction/connection tương ứng. [Các thuộc tính Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)

Giữ transaction ngắn theo unit of work. Một transaction báo cáo kéo dài có thể giữ snapshot/phiên bản hoặc khóa lâu, làm tăng chi phí hệ thống dù không ghi dữ liệu.

## 13. Isolation của method trong không tự nâng transaction ngoài

Giả sử service A đã mở READ_COMMITTED rồi gọi service B khai báo SERIALIZABLE với propagation REQUIRED.

```text
A: transaction đang tồn tại
  → B: REQUIRED tham gia transaction của A
```

Thông thường B dùng đặc tính transaction ngoài, không tự nâng mức đang chạy chỉ vì annotation của B yêu cầu cao hơn. Spring cho phép bật validation để từ chối một số mismatch thay vì âm thầm tham gia. [Propagation và existing transaction](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-propagation.html)

Cần xác định điểm nào thật sự mở physical transaction. Tương tự, self-invocation không đi qua proxy theo cấu hình proxy thông thường có thể làm annotation không được áp dụng như ý định.

REQUIRES_NEW có thể mở transaction độc lập với đặc tính riêng, nhưng cũng thay đổi tính atomic và cần thêm tài nguyên. Không dùng nó chỉ như một mẹo nâng isolation rồi bỏ qua việc phần trong/ngoài commit độc lập.

## 14. Khả năng hỗ trợ phải đi qua nhiều lớp

Chuỗi cần đối chiếu:

```text
@Transactional isolation
  → transaction manager
  → JpaDialect/provider integration
  → JDBC connection/driver
  → database và cấu hình session
```

JPA API chuẩn không cung cấp một cách portable đơn giản để set mọi mức JDBC isolation cho mọi provider. Transaction manager/dialect phải hỗ trợ cách áp dụng thích hợp. Ví dụ DefaultJpaDialect có thể từ chối non-default isolation thay vì tự mô phỏng. [API DefaultJpaDialect](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/orm/jpa/DefaultJpaDialect.html)

Khi một mức không được hỗ trợ, có thể gặp lỗi cấu hình/thực thi, hoặc driver/database ánh xạ theo khả năng của nó. Không bỏ qua exception hoặc chỉ kiểm tra annotation còn nằm trong source code.

Nếu cần kiểm tra mức thật trên PostgreSQL trong transaction hiện hành:

```sql
show transaction_isolation;
```

Các hệ khác có cú pháp/diagnostic khác. Phải chạy trên connection đang thuộc transaction cần khảo sát; mở một connection mới rồi đọc mặc định của nó không chứng minh mức của giao dịch service.

## 15. First-level cache có thể che hiện tượng đọc tại database

Ví dụ:

```java
Account first = entityManager.find(Account.class, id);
Account second = entityManager.find(Account.class, id);
```

Trong cùng persistence context, cả hai có thể trỏ tới cùng managed instance. Database đã có một bản commit mới không tự buộc `find` nạp lại thuộc tính của entity đó.

Vì vậy, thấy `first.getBalance()` và `second.getBalance()` bằng nhau không đủ để kết luận database đang chạy REPEATABLE_READ.

Khi khảo sát isolation:

- Dùng SQL/scalar query thực sự đi tới database để quan sát giá trị.
- Hoặc dùng refresh/clear có chủ đích, hiểu tác động tới state managed.
- Kiểm soát cache cấp hai/query cache nếu chúng có thể tham gia.
- Không có thay đổi dirty ngoài mục tiêu làm auto-flush phát SQL chen vào lịch thử.

`clear` không mở transaction mới và không thay snapshot của database. Ngược lại, refresh ở RR có thể vẫn đọc theo góc nhìn transaction của engine; nó không phải lệnh phá isolation để lấy mọi commit mới nhất ngoài hợp đồng.

## 16. Thực hành hai session PostgreSQL

Chuẩn bị dữ liệu lab và commit trước khi mở các giao dịch khảo sát:

```sql
create table isolation_demo (
    id bigint primary key,
    balance integer not null
);

insert into isolation_demo (id, balance) values (1, 100);
```

### 16.1. Quan sát READ COMMITTED

Session A, bước đầu:

```sql
begin isolation level read committed;
select balance from isolation_demo where id = 1;
-- 100
```

Sau đó session B:

```sql
begin;
update isolation_demo set balance = 120 where id = 1;
commit;
```

Quay lại session A:

```sql
select balance from isolation_demo where id = 1;
-- 120 trong lịch chạy đã mô tả.
commit;
```

Hai lần đọc trong A đều không bẩn, nhưng thấy hai giá trị committed khác nhau.

### 16.2. Quan sát REPEATABLE READ

Reset dữ liệu và commit trước lần thử mới:

```sql
update isolation_demo set balance = 100 where id = 1;
```

Session A:

```sql
begin isolation level repeatable read;
select balance from isolation_demo where id = 1;
-- 100, thiết lập góc nhìn cần quan sát.
```

Session B cập nhật thành `120` và commit như trước. Session A tiếp tục:

```sql
select balance from isolation_demo where id = 1;
-- Vẫn 100 ở lần đọc theo snapshot này.
commit;
```

Trong các bước reset, bảo đảm session không còn nằm trong một transaction chưa commit. Không để một thao tác UPDATE chưa commit vô tình biến phép thử thành một bài kiểm tra chờ khóa khác.

## 17. Kiểm thử đồng thời có lịch rõ ràng

Một bài test đáng tin cậy cần ít nhất hai transaction/connection độc lập và các mốc phối hợp:

```text
T1 bắt đầu → T1 đọc lần 1
                 ↓ tín hiệu cho T2
T2 bắt đầu → T2 ghi → T2 commit
                 ↓ tín hiệu trở lại T1
T1 đọc lần 2 → T1 kết thúc
```

Trong Java có thể dùng latch/barrier với deadline hữu hạn để kiểm soát các mốc. Đừng dùng sleep tùy ý làm bằng chứng transaction khác đã commit xong.

Các điều kiện cần giữ:

- Không có transaction test bao quanh vô tình gom hoặc che các ranh giới.
- Không dùng một EntityManager chung không an toàn giữa các thread.
- Pool đủ connection cho các giao dịch đồng thời của kịch bản.
- Fixture được commit và nhìn thấy trước khi thread thử bắt đầu.
- Có timeout và cleanup để test không treo khi statement bị block.
- Kỳ vọng gồm cả giá trị đọc, kết quả commit/abort và dữ liệu cuối.

Nếu test chỉ gọi hai repository method tuần tự trong một transaction, nó chưa kiểm tra tương tác giữa hai transaction.

## 18. Retry là một phần của thiết kế ở mức cô lập cao

Một database có thể bảo vệ invariant bằng cách từ chối một lịch thực thi thay vì bắt mọi giao dịch chờ tới khi đều thành công. Serializable conflict, optimistic locking hoặc deadlock có thể yêu cầu chạy lại.

Retry nên:

1. Bắt đúng nhóm lỗi được hệ thống xác định là có thể retry.
2. Kết thúc transaction thất bại.
3. Mở transaction mới và thực hiện lại toàn unit of work với dữ liệu đọc lại.
4. Có giới hạn số lần và thời gian, backoff phù hợp.
5. Bảo đảm tác động bên ngoài không bị lặp ngoài ý định.

Không chỉ retry câu UPDATE cuối trong một transaction đã thất bại. Các quyết định trước đó có thể dựa trên snapshot không còn phù hợp.

Email, thanh toán hoặc HTTP call không tự rollback theo DB transaction. Nếu chúng nằm trong unit of work cần chạy lại, dùng idempotency hoặc cơ chế như outbox theo yêu cầu nghiệp vụ.

## 19. Chọn cơ chế từ invariant, không chỉ từ tên mức

| Yêu cầu | Cơ chế nên đánh giá |
|---|---|
| Đọc một hàng đã commit cho mỗi request | Mức mặc định/RC nếu đủ theo workload |
| Báo cáo nhiều query cần cùng góc nhìn | Transaction-level snapshot được DB hỗ trợ và test phù hợp |
| Tránh ghi đè bản entity cũ | @Version hoặc cơ chế khóa/cập nhật điều kiện |
| Giữ số lượng không âm | UPDATE nguyên tử có điều kiện và DB constraint |
| Rule liên quan nhiều hàng cùng nhóm | Serializable thích hợp, khóa điểm điều phối hoặc thiết kế lại invariant |
| Đảm bảo duy nhất một business key | UNIQUE constraint, cùng chính sách xử lý conflict |

Isolation không thay constraint. Constraint cũng không tự thay thế mọi lịch đọc-rồi-ghi. Chọn các lớp phối hợp cần thiết rồi kiểm thử trường hợp cạnh tranh có thể làm sai rule.

Không tăng mọi transaction lên SERIALIZABLE như một tối ưu mặc định. Đánh giá tần suất xung đột, thời gian giao dịch, retry, phạm vi khóa/snapshot và ảnh hưởng tới throughput.

## 20. Các lỗi thường gặp

| Nhầm lẫn | Hậu quả | Hướng xử lý |
|---|---|---|
| @Transactional mặc nhiên có snapshot ổn định toàn giao dịch | Báo cáo ghép dữ liệu khác thời điểm | Xác minh mức và kiểu read trên DB đích |
| DEFAULT luôn là READ_COMMITTED | Đánh giá sai môi trường có cấu hình khác | Kiểm tra default ở connection/transaction thực |
| RR luôn có phantom trên mọi DB | Kết luận sai với implementation mạnh hơn | Phân biệt bảng chuẩn với hành vi engine |
| Không thấy phantom nên không thể write skew | Bỏ sót invariant nhiều hàng | Kiểm thử lịch đọc/ghi tương ứng |
| Version từng hàng bảo vệ mọi quy tắc toàn nhóm | Hai transaction sửa hàng khác nhau vẫn vi phạm | Dùng cơ chế bảo vệ phạm vi invariant |
| Find cùng ID hai lần chứng minh DB isolation | Cache JPA che lần đọc mới | Dùng scalar/SQL hoặc refresh có kiểm soát |
| Method trong khai báo mức cao hơn sẽ nâng outer transaction | Thực tế vẫn tham gia mức ngoài | Xác định điểm mở transaction và validation mismatch |
| DB hỗ trợ một mức nên mọi provider đều set được | Gặp lỗi ở dialect/driver | Kiểm tra toàn chuỗi integration |
| Chỉ test giá trị, bỏ qua commit | Bỏ sót abort/conflict ở cuối giao dịch | Kiểm tra kết quả transaction và state cuối |
| Retry trong context đã lỗi | Quyết định dựa trên state cũ hoặc transaction đã hỏng | Retry toàn unit trong transaction mới |

## 21. Bài thực hành

Trên database thực mà dự án chọn:

1. Ghi rõ phiên bản, engine, driver và default isolation có hiệu lực.
2. Chạy lịch hai session cho non-repeatable read ở RC và mức transaction snapshot tương ứng.
3. Tạo một predicate count để khảo sát phantom với plain read.
4. So sánh plain read với locking read nếu engine có sự khác biệt.
5. Thiết kế lịch lost update và kiểm tra tác động của @Version hoặc UPDATE điều kiện.
6. Thiết kế rule nhiều hàng như ví dụ người trực, xác nhận cơ chế nào thực sự bảo vệ.
7. Kiểm tra transaction lồng REQUIRED có làm khai báo isolation bên trong được áp dụng không.
8. Viết một test có latch/deadline, thu cả kết quả đọc, commit/abort và state cuối.

Không dùng kết quả của H2 hoặc một engine local khác để khẳng định database production có cùng ngữ nghĩa đồng thời. Fixture có thể nhỏ nhưng đường thực thi và các cấu hình isolation quan trọng phải đúng.

## 22. Tiêu chí hoàn thành

Sau bài học, cần thực hiện được:

- Phân biệt dirty read, non-repeatable read, phantom, lost update và write skew.
- Đọc bảng isolation như một mô hình bảo đảm, có xét implementation thực tế.
- Nêu các khác biệt quan trọng giữa PostgreSQL, InnoDB, SQL Server và Oracle trong phạm vi đang dùng.
- Đặt isolation tại ranh giới mở transaction và hiểu REQUIRED không tự nâng mức ngoài.
- Kiểm tra khả năng manager/dialect/driver và mức thật ở DB.
- Tránh dùng state trong first-level cache làm bằng chứng duy nhất về lần đọc DB.
- Kiểm thử hai transaction có lịch rõ và có chính sách retry phù hợp.
- Chọn isolation cùng constraint/locking/cập nhật điều kiện theo invariant nghiệp vụ.

Isolation là hợp đồng giữa các giao dịch đồng thời do hạ tầng database thực hiện. Hiểu tên mức là điểm khởi đầu; tính đúng đắn của tầng persistence cần được chứng minh trên lịch đọc/ghi, engine và ranh giới transaction mà ứng dụng thực sự sử dụng.