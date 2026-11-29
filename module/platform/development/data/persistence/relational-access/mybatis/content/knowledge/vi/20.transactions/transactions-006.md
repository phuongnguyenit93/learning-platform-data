# Mức cô lập và các hành vi cần kiểm chứng ở hệ quản trị

Mức cô lập xác định cách các giao dịch đồng thời quan sát và tác động dữ liệu của nhau. MyBatis có thể yêu cầu một mức qua JDBC hoặc tham gia giao dịch do Spring quản lý, nhưng cơ chế khóa, snapshot, xung đột và thời điểm đọc thực tế vẫn do hệ quản trị cùng cấu hình quyết định.

Không nên chọn mức cô lập chỉ bằng một bảng lý thuyết rồi kết luận mọi ca cập nhật đều đúng. Cần xác định điều bất biến của nghiệp vụ, loại câu SQL đang chạy và hành vi đồng thời cần được kiểm chứng trên database đích. Một phép thử còn phải loại trừ ảnh hưởng của cache MyBatis để thật sự quan sát database.

## 1. Mức cô lập không giống tính nguyên tử

Tính nguyên tử giúp một giao dịch gồm nhiều bước cùng được chấp nhận hoặc cùng bị hủy. Mức cô lập trả lời câu hỏi khác: khi hai giao dịch cùng chạy, mỗi giao dịch có thể thấy gì và dựa vào đó đưa ra quyết định nào?

Ví dụ hai giao dịch đều đọc số lượng còn lại là `10`, tự tính giá trị mới là `9` rồi ghi `9`. Cả hai giao dịch có thể tự nguyên tử, nhưng kết quả nghiệp vụ vẫn sai nếu cần ghi nhận hai lần trừ còn `8`.

Đặt `@Transactional` không tự chứng minh một quy trình “đọc, kiểm tra, ghi” an toàn trước cạnh tranh. Cần xem isolation, câu lệnh ghi, khóa, version và constraint phối hợp ra sao.

## 2. Những hiện tượng cần gọi tên đúng

| Hiện tượng | Ý nghĩa |
|---|---|
| Dirty read | Đọc thay đổi của giao dịch khác chưa commit |
| Nonrepeatable read | Đọc lại dữ liệu đã đọc và thấy giá trị thay đổi bởi giao dịch khác đã commit |
| Phantom read | Đọc lại một điều kiện tìm kiếm và thấy tập bản ghi phù hợp thay đổi |
| Lost update | Một thay đổi bị ghi đè do quyết định ghi dựa trên dữ liệu cũ |
| Write skew | Hai giao dịch sửa các dòng khác nhau nhưng kết quả chung vi phạm một điều kiện liên dòng |
| Serialization anomaly | Kết quả các giao dịch thành công không tương đương một thứ tự chạy tuần tự hợp lệ |

Lost update và write skew giúp nhận diện những lỗi nghiệp vụ mà việc chỉ kiểm tra dirty read chưa đủ phát hiện.

Một cách nhìn tối thiểu thường dùng khi học các mức chuẩn:

| Mức | Dirty read | Nonrepeatable read | Phantom theo mô hình tối thiểu |
|---|---|---|---|
| READ UNCOMMITTED | Có thể | Có thể | Có thể |
| READ COMMITTED | Không được phép | Có thể | Có thể |
| REPEATABLE READ | Không được phép | Không được phép | Có thể |
| SERIALIZABLE | Không được phép | Không được phép | Không được phép |

Hệ quản trị có thể cung cấp bảo đảm mạnh hơn ở một mức hoặc triển khai bằng cơ chế khác nhau. Serializable cũng có thể từ chối một giao dịch để giữ bảo đảm, không có nghĩa mọi giao dịch luôn hoàn tất mà không chờ hoặc không lỗi.

## 3. Yêu cầu mức cô lập với SqlSession thuần

MyBatis có enum `TransactionIsolationLevel` và các overload mở session:

```java
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.TransactionIsolationLevel;

try (SqlSession session = sqlSessionFactory.openSession(
        TransactionIsolationLevel.REPEATABLE_READ)) {
    // Các statement của phạm vi giao dịch này.
    // Commit khi có ghi thành công; rollback khi công việc bị hủy.
}
```

Với cách dùng JDBC thông thường, overload này tạo session không auto-commit và yêu cầu mức được chọn. Nếu dùng `openSession()` không chỉ rõ, isolation thường dựa trên datasource/driver. Các mức tiêu chuẩn được enum biểu diễn gồm `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`, cùng `NONE` cho khả năng JDBC tương ứng; không coi `NONE` là một chính sách nghiệp vụ nên chọn để tăng tốc.

Có thể đọc mức JDBC đang báo trên connection của chính giao dịch:

```java
int actualJdbcLevel = session.getConnection().getTransactionIsolation();
```

Thông tin này hữu ích nhưng không thay thế kiểm tra các tùy chọn database như row versioning, loại bảng, query hint hoặc hành vi khóa. Một số tính năng riêng, chẳng hạn chế độ snapshot của một hệ quản trị, không đơn giản là thêm một giá trị cùng tên vào enum MyBatis.

Các overload và mức JDBC được mô tả trong [Java API của MyBatis](https://mybatis.org/mybatis-3/java-api.html#sqlsessionfactory).

## 4. Cấu hình trong Spring cần đúng giao dịch thực sự được tạo

Ví dụ khai báo isolation trên service:

```java
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(isolation = Isolation.REPEATABLE_READ)
public void performConsistentWork() {
    // Gọi các Mapper do MyBatis-Spring quản lý.
}
```

Đoạn này giả định cơ chế proxy giao dịch hoạt động và transaction manager quản lý đúng datasource. Nếu phương thức tham gia một giao dịch bên ngoài theo propagation thông thường, nó có thể dùng đặc tính của giao dịch ngoài thay vì tạo một giao dịch vật lý mới với isolation vừa khai báo.

Vì vậy, việc nhìn thấy annotation không đủ chứng minh connection đang ở mức mong muốn. Cần kiểm tra đường gọi, propagation, manager và trạng thái transaction thực tế. Xem [quy tắc tham gia giao dịch của Spring](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

Không tự mở một raw session khác trong method rồi mặc định nó chia sẻ isolation và transaction với Mapper Spring đang được inject.

## 5. Cùng tên mức cô lập, hành vi có thể khác giữa database

### PostgreSQL

PostgreSQL mặc định READ COMMITTED; một SELECT thường đọc snapshot tại thời điểm statement bắt đầu. READ UNCOMMITTED được xử lý như READ COMMITTED. REPEATABLE READ của PostgreSQL không cho phantom read trong các lần đọc snapshot nhưng vẫn có thể có bất thường tuần tự hóa; SERIALIZABLE có thể yêu cầu retry khi phát hiện xung đột. Xem [tài liệu PostgreSQL về isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Không suy ra “đọc lặp lại cùng dữ liệu” đồng nghĩa mọi quy tắc liên dòng đều được bảo vệ.

### MySQL InnoDB

InnoDB mặc định REPEATABLE READ. Các consistent read thông thường dùng snapshot được thiết lập từ lần đọc phù hợp đầu tiên trong transaction. Locking read và các statement ghi có cơ chế khóa khác với plain SELECT; index cùng kiểu điều kiện duy nhất hoặc khoảng ảnh hưởng phạm vi khóa. READ COMMITTED tạo snapshot mới cho từng consistent read. Xem [tài liệu InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html).

Không đem kết quả của một plain SELECT áp nguyên sang `SELECT ... FOR UPDATE` hoặc UPDATE trong cùng ca sử dụng mà không kiểm chứng.

### SQL Server

READ COMMITTED là mức mặc định của SQL Server, nhưng hành vi đọc còn phụ thuộc `READ_COMMITTED_SNAPSHOT`: có thể dùng khóa hoặc row versioning theo cấu hình. REPEATABLE READ giữ bảo vệ các dòng đã đọc nhưng vẫn có thể có phantom; SNAPSHOT là một chế độ riêng cần điều kiện cấu hình tương ứng. Xem [tài liệu SQL Server](https://learn.microsoft.com/en-us/sql/t-sql/statements/set-transaction-isolation-level-transact-sql).

Cùng một giá trị JDBC READ COMMITTED không mô tả hết cơ chế database đang dùng. Môi trường phát triển và production có các tùy chọn khác nhau có thể cho thời gian chờ và kết quả cạnh tranh khác nhau.

## 6. Cache MyBatis có thể làm phép thử isolation sai lệch

Giả sử giao dịch A gọi cùng một statement SELECT hai lần với cùng tham số. Nếu session dùng cache cục bộ theo `SESSION`, lần đọc sau có thể nhận dữ liệu từ cache thay vì gửi lại truy vấn đến database.

Kết quả “hai lần đọc giống nhau” lúc đó không chứng minh database đang bảo đảm repeatable read.

Khi kiểm chứng isolation, cần chủ động kiểm soát cache, chẳng hạn cấu hình riêng cho kiểm thử:

```java
configuration.setLocalCacheScope(
        org.apache.ibatis.session.LocalCacheScope.STATEMENT);
```

Và không dùng cache cấp hai cho statement thăm dò:

```java
@Select("SELECT value_num FROM isolation_probe WHERE id = #{id}")
@Options(useCache = false)
Integer readValue(@Param("id") long id);
```

Một cách khác là xóa cache cục bộ trước lần đọc cần quan sát:

```java
session.clearCache();
```

Nhưng `useCache=false` chỉ liên quan cache cấp hai của statement; nó không tự thay thế việc kiểm soát cache cục bộ. Tương tự, chỉ `clearCache` không phải một chiến lược chung để bỏ qua mọi lớp cache.

Thiết lập phải được thực hiện trong cấu hình kiểm thử phù hợp, không thay đổi tùy tiện một `Configuration` đang phục vụ các tác vụ đồng thời. Ghi nhận SQL thực sự chạy để biết phép thử đang quan sát database hay cache.

## 7. Thiết kế một bộ thăm dò nhỏ, không dùng chung session

Schema kiểm thử riêng:

```sql
CREATE TABLE isolation_probe (
    id BIGINT PRIMARY KEY,
    category VARCHAR(30) NOT NULL,
    value_num INTEGER NOT NULL
);
```

Mapper thăm dò:

```java
package com.example.isolation;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface IsolationProbeMapper {
    @Select("SELECT value_num FROM isolation_probe WHERE id = #{id}")
    @Options(useCache = false)
    Integer readValue(@Param("id") long id);

    @Select("SELECT COUNT(*) FROM isolation_probe WHERE category = #{category}")
    @Options(useCache = false)
    Long countByCategory(@Param("category") String category);

    @Update("UPDATE isolation_probe SET value_num = #{value} WHERE id = #{id}")
    int updateValue(@Param("id") long id, @Param("value") int value);

    @Insert({
        "INSERT INTO isolation_probe (id, category, value_num)",
        "VALUES (#{id}, #{category}, #{value})"
    })
    int insert(@Param("id") long id,
               @Param("category") String category,
               @Param("value") int value);
}
```

Đăng ký Mapper trong cấu hình kiểm thử đã kiểm soát cache. Chuẩn bị và commit dữ liệu ban đầu trước khi bắt đầu hai transaction cần quan sát.

Mỗi tác vụ A/B phải có session và connection độc lập. Không chạy hai thread trên cùng `SqlSession`; đó là dùng sai vòng đời chứ không phải kiểm chứng database concurrency. Pool cần đủ connection cho các giao dịch đang được điều phối.

Dùng latch/barrier có timeout để tạo lịch chạy xác định. Không chỉ chèn `sleep` rồi hy vọng thứ tự hai thread luôn giống nhau.

## 8. Kịch bản nonrepeatable read

Dữ liệu ban đầu: `id=1`, `value_num=100`, đã commit.

| Bước | Giao dịch A | Giao dịch B |
|---|---|---|
| 1 | Bắt đầu với isolation cần thử | Chưa ghi |
| 2 | Đọc id=1, nhận 100 | Chờ tín hiệu A đã đọc |
| 3 | Giữ transaction mở | Cập nhật value_num=200, thử commit |
| 4 | Đọc lại id=1 khi lịch thử cho phép | Hoàn tất hoặc đang chờ khóa |
| 5 | Kết thúc transaction | Hoàn tất nếu trước đó bị chặn |

Không định nghĩa mọi mức đều phải đi qua bước “B commit xong rồi A đọc lần hai”. Với một cơ chế giữ khóa đọc, B có thể bị chặn đến khi A kết thúc. Nếu bộ kiểm thử cứ đợi B commit vô hạn trong khi A vẫn giữ khóa, chính lịch thử tạo ra treo chờ.

Cần ghi nhận ít nhất:

- Giá trị A nhìn thấy ở mỗi lần đọc.
- B có được commit trước khi A kết thúc không.
- Có chờ khóa, timeout hay exception nào không.
- SQL lần hai có thực sự tới database không.

READ COMMITTED thường cho phép giá trị đọc lại thay đổi sau khi B commit, còn mức giữ snapshot hoặc khóa có thể tạo hành vi khác. Kết luận phải gắn với database, cấu hình và loại SELECT đã dùng.

## 9. Kịch bản phantom và range locking

Dữ liệu ban đầu có hai dòng `category='OPEN'`. A đếm hoặc đọc danh sách dòng OPEN, B thêm một dòng OPEN mới.

```text
A: SELECT ... WHERE category = 'OPEN'
B: INSERT một dòng mới có category = 'OPEN'
B: thử COMMIT
A: chạy lại cùng điều kiện
```

Các kết quả cần quan sát có thể khác nhau:

- A thấy thêm dòng mới.
- A giữ tập nhìn thấy cũ nhờ snapshot.
- B bị chặn bởi cơ chế khóa phạm vi.
- Một giao dịch bị từ chối để giữ isolation.

Giữ một snapshot ổn định và chặn việc insert mới không phải cùng một cơ chế, dù A có thể nhìn thấy cùng số dòng trong cả hai trường hợp.

Lặp lại kịch bản với plain SELECT, locking read và index thực tế mà sản phẩm dùng nếu chúng thuộc ca sử dụng. Thay đổi index hoặc phạm vi điều kiện có thể ảnh hưởng khóa và hiệu năng; đừng đánh giá từ một bảng kiểm thử không có cấu trúc truy cập tương đương.

## 10. Lost update: kiểm chứng cách ghi, không chỉ cách đọc

Một phép thử với hai giao dịch cùng đọc `value_num=10`, cùng tính `9` rồi ghi giá trị tuyệt đối có thể làm mất một lần thay đổi:

```sql
UPDATE isolation_probe SET value_num = 9 WHERE id = 1;
```

Nếu nghiệp vụ là giảm một đơn vị, một câu cập nhật tương đối có điều kiện thường mô tả ý định rõ hơn:

```sql
UPDATE isolation_probe
SET value_num = value_num - 1
WHERE id = #{id}
  AND value_num >= 1;
```

Hoặc dùng optimistic locking với một cột phiên bản:

```sql
UPDATE some_table
SET some_value = #{newValue}, version = version + 1
WHERE id = #{id} AND version = #{expectedVersion};
```

Đây là hai giao thức ghi khác nhau, cần chọn theo nghiệp vụ. Không kết luận mọi lost update được tự động ngăn chỉ vì transaction chạy ở REPEATABLE READ; hành vi cập nhật đồng thời phụ thuộc database và SQL.

Cần kiểm tra số dòng bị tác động, trạng thái cuối cùng và cách service phản hồi khi một yêu cầu không còn phù hợp. Nếu dùng version, mọi đường ghi liên quan phải tuân thủ giao thức đó.

## 11. Write skew: các dòng riêng lẻ đúng nhưng điều kiện chung sai

Giả sử có hai điểm tiếp nhận A và B đang mở; quy tắc là luôn phải có ít nhất một điểm mở.

```text
T1 đọc: A mở, B mở -> quyết định đóng A.
T2 đọc: A mở, B mở -> quyết định đóng B.
T1 sửa dòng A.
T2 sửa dòng B.
Cả hai commit -> không còn điểm nào mở.
```

Hai giao dịch không nhất thiết ghi cùng một dòng, nên chỉ kiểm tra version trên từng dòng riêng không tự bảo vệ điều kiện chung. Một snapshot lặp lại được cũng không mặc nhiên giải quyết vấn đề này.

Những hướng cần đánh giá gồm transaction SERIALIZABLE với cơ chế retry, khóa một tài nguyên điều phối chung hoặc thiết kế lại dữ liệu/constraint để việc quyết định và ghi được phối hợp đúng. Nếu khóa nhiều dòng, thứ tự khóa và phạm vi khóa phải thống nhất để tránh tạo tranh chấp không cần thiết.

Kịch bản kiểm chứng cần xác nhận điều bất biến cuối cùng, không chỉ rằng mỗi UPDATE trả một dòng. Khi một giao dịch bị từ chối vì xung đột tuần tự hóa, đó có thể là hành vi bảo vệ đúng, không phải bằng chứng SERIALIZABLE “không chạy được”.

## 12. Serializable vẫn cần xử lý lỗi và retry đúng đơn vị

Mức cô lập cao không loại bỏ deadlock, serialization failure hoặc lock timeout. Nó có thể chuyển một kết quả nghiệp vụ sai thành một transaction bị từ chối, và ứng dụng cần có chính sách phù hợp.

Nếu lỗi được xác định là có thể retry theo database/driver, thường phải rollback và thử lại **toàn bộ transaction nghiệp vụ** từ dữ liệu mới. Chỉ chạy lại statement cuối trong một transaction đã lỗi hoặc tiếp tục dùng các quyết định đọc cũ có thể làm mất ý nghĩa bảo vệ.

Chính sách retry nên có giới hạn, cách giãn nhịp phù hợp và bảo đảm không nhân đôi tác dụng phụ. Không retry mọi exception như lỗi validation hoặc vi phạm constraint nghiệp vụ không thể tự hết.

Sau timeout hoặc deadlock, trạng thái transaction có thể khác giữa các hệ quản trị và loại lỗi. Để tránh tiếp tục một trạng thái không rõ, chủ sở hữu cần kết thúc/rollback đúng và thiết lập một phạm vi mới cho lần thử nếu chính sách cho phép.

## 13. Những điều cần ghi lại trong kết quả kiểm chứng

| Nhóm thông tin | Nội dung |
|---|---|
| Môi trường | Hệ quản trị, phiên bản, driver, storage engine nếu có |
| Isolation | Mức được yêu cầu và mức/tùy chọn thực tế đang áp dụng |
| Giao dịch | Auto-commit, phạm vi begin/commit/rollback, manager |
| SQL | Plain SELECT, locking read, UPDATE, điều kiện và index liên quan |
| Cache | Local cache, cache cấp hai và bằng chứng SQL chạy thật |
| Lịch đồng thời | Các mốc A/B đã đọc, đã ghi, đang chờ, đã commit |
| Kết quả | Giá trị thấy được, số dòng, thời gian chờ, exception |
| Nghiệp vụ | Điều bất biến cuối cùng còn được giữ hay không |

Không dùng một kiểm thử chạy trên database in-memory khác cơ chế cạnh tranh để suy ra chắc chắn hành vi production. Môi trường thử cần đại diện cho hệ quản trị đích, đặc biệt với snapshot, range lock và deadlock.

Khi chọn mức cô lập cho ứng dụng MyBatis, hãy bắt đầu từ điều kiện dữ liệu cần bảo vệ rồi kiểm chứng lịch giao dịch cụ thể. Isolation, câu SQL có điều kiện, constraint, khóa hoặc version và chính sách retry phải tạo thành một hợp đồng nhất quán; tên enum hoặc annotation chỉ là một phần của hợp đồng đó.