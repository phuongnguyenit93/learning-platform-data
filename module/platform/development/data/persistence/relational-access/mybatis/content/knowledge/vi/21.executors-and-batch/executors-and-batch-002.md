# Tái sử dụng câu lệnh với ExecutorType.REUSE

`ExecutorType.REUSE` yêu cầu MyBatis giữ lại các JDBC statement phù hợp để dùng tiếp trong phạm vi executor của một session. Nếu nhiều thao tác tạo cùng SQL nhưng bind các giá trị khác nhau, MyBatis có thể giảm số lần chuẩn bị statement so với SIMPLE.

REUSE không phải cache kết quả và không phải batch. Một UPDATE vẫn được thực thi khi gọi; các giá trị được bind lại cho từng lần. Tác dụng chủ yếu nằm ở vòng đời statement, không phải bỏ qua việc truy cập cơ sở dữ liệu hoặc gom mọi thao tác thành một lần thực thi.

## 1. Đặt REUSE vào đúng vị trí

Ba executor thường gặp:

| Executor | Trọng tâm | Thời điểm DML thông thường được thực thi |
| --- | --- | --- |
| SIMPLE | Tạo và sử dụng statement cho từng thao tác theo cơ chế thông thường | Khi gọi thao tác |
| REUSE | Tái sử dụng statement có SQL phù hợp trong phiên | Khi gọi thao tác |
| BATCH | Tích lũy các thao tác có thể thực thi theo batch | Có thể chờ tới flush hoặc một điểm thực thi liên quan |

Với một chuỗi thao tác cùng SQL trong một session, hình dung:

```text
SIMPLE
  prepare -> bind giá trị A -> execute -> đóng statement
  prepare -> bind giá trị B -> execute -> đóng statement

REUSE
  prepare -> bind giá trị A -> execute
  dùng lại -> bind giá trị B -> execute
  kết thúc phạm vi -> đóng statement được giữ
```

Đây là mô tả khái niệm về vòng đời JDBC statement. JDBC driver, pool và cơ sở dữ liệu còn có các lớp tối ưu riêng.

```mermaid
flowchart LR
    A[Mapper call] --> B[SQL cuối cùng]
    B --> C{Đã có statement phù hợp trong executor?}
    C -->|Chưa| D[Chuẩn bị statement]
    C -->|Có| E[Dùng lại statement]
    D --> F[Bind giá trị của lần gọi]
    E --> F
    F --> G[Execute trên DB]
```

## 2. Mở session với REUSE

MyBatis thuần:

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.REUSE, false)) {
    // Gọi mapper trong phạm vi session này.
}
```

Tham số `false` thể hiện không auto-commit trong đường JDBC transaction thông thường. Executor type và auto-commit là hai lựa chọn khác nhau.

Có thể đặt mặc định trong cấu hình:

```xml
<settings>
    <setting name="defaultExecutorType" value="REUSE"/>
</settings>
```

Mặc định toàn cục có ảnh hưởng tới những chỗ mở phiên không chọn executor riêng. Chỉ đổi sau khi hiểu các phạm vi sử dụng; không cần đổi toàn ứng dụng để thử một tác vụ có mẫu SQL lặp lại.

Ví dụ cần biết rõ mình dùng REUSE có thể chọn tường minh tại điểm mở session. Không tự tạo một instance executor rồi gắn vào session ở code nghiệp vụ.

## 3. Một ví dụ UPDATE cùng SQL, nhiều bộ giá trị

Giả sử bảng `app_account` có khóa `id` và cột boolean `enabled`.

Mapper:

```java
public interface AccountMapper {
    @Update("""
        UPDATE app_account
        SET enabled = #{enabled}
        WHERE id = #{id}
        """)
    int setEnabled(
            @Param("id") Long id,
            @Param("enabled") boolean enabled);
}
```

Annotation thuộc `org.apache.ibatis.annotations`; ví dụ dùng Java 17 text block.

Luồng cập nhật:

```java
public long enableAccounts(List<Long> accountIds) {
    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.REUSE, false)) {
        try {
            AccountMapper mapper = session.getMapper(AccountMapper.class);
            long affectedRows = 0;

            for (Long accountId : accountIds) {
                affectedRows += mapper.setEnabled(accountId, true);
            }

            session.commit();
            return affectedRows;
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}
```

`List` thuộc `java.util`. Factory được cấu hình MyBatis JDBC độc lập và đã đăng ký mapper.

Mỗi lần gọi tạo cùng SQL có placeholder tương đương:

```sql
UPDATE app_account SET enabled = ? WHERE id = ?
```

ID khác nhau không làm SQL đổi hình dạng, vì giá trị được bind riêng. REUSE có thể giữ statement và parameterize lại cho từng ID.

Phương thức vẫn gọi DB cho từng UPDATE. Nó không tự biến vòng lặp thành một câu UPDATE nhiều ID và không có thời điểm chờ batch giống BATCH.

`affectedRows` là tổng số hàng driver báo cho các thao tác, không nhất thiết số tài khoản duy nhất trong danh sách. Nếu danh sách có ID trùng hoặc cập nhật giá trị không đổi, cần diễn giải theo hợp đồng nghiệp vụ và cách driver báo số hàng tác động.

## 4. Tái sử dụng dựa trên SQL, không dựa trên giá trị

Trong REUSE, SQL cuối cùng là yếu tố quan trọng để tìm statement có thể dùng lại. Điều này dẫn tới các trường hợp khác nhau:

| Thao tác | SQL có thể giống nhau không? | Khả năng reuse |
| --- | --- | --- |
| `WHERE id = #{id}`, đổi ID | Có | Phù hợp để tái sử dụng |
| Thêm hoặc bỏ một điều kiện động | Không nhất thiết | Có thể tạo statement riêng theo hình dạng |
| `IN` với số placeholder khác nhau | Thường khác | Có thể có nhiều statement |
| Chèn giá trị vào SQL bằng `${...}` | SQL có thể đổi theo từng giá trị | Giảm khả năng reuse, đồng thời có vấn đề về ranh giới dữ liệu |
| Cùng ý nghĩa nhưng khác comment hoặc khoảng trắng | Văn bản SQL có thể khác | Không mặc định được chuẩn hóa thành cùng khóa |

REUSE không phải một bộ phân tích ngữ nghĩa tìm mọi câu SQL tương đương. Hai câu nhìn giống nhau về nghiệp vụ chưa chắc cùng văn bản SQL mà executor dùng.

Không ghép giá trị vào SQL để cố điều khiển reuse. Cách đúng vẫn là giữ cấu trúc cần thiết và bind dữ liệu bằng `#{...}`.

### SQL động vẫn dùng được

REUSE không cấm SQL động. Một session có thể gặp nhiều hình dạng SQL và giữ các statement tương ứng theo cơ chế của nó.

Tuy nhiên, nếu mỗi lần gọi đều tạo một SQL mới, lợi ích tái sử dụng thấp hơn. Số statement được giữ cũng có thể tăng trong một session dài.

Không ép mọi điều kiện vào một mẫu SQL khó tối ưu chỉ để văn bản luôn giống nhau. Hiệu quả của execution plan và tính đúng nghiệp vụ quan trọng hơn số lần prepare giảm trên giấy.

## 5. Phạm vi reuse nằm trong session/executor

Hai session riêng không tự chia sẻ statement do REUSE của MyBatis giữ:

```text
session A: prepare và giữ statement A
session B: có phạm vi executor riêng, không mượn trực tiếp statement A
```

Statement JDBC gắn với connection và trạng thái của nó. REUSE không tạo một kho PreparedStatement dùng chung giữa mọi connection trong pool.

Vì vậy, một ứng dụng mở session mới cho mỗi mapper call có thể không thu được lợi ích reuse xuyên những lời gọi đó. Mẫu có nhiều thao tác cùng SQL trong cùng một phạm vi session mới thể hiện tác dụng rõ hơn.

Không kéo dài session qua nhiều request hoặc chia sẻ giữa nhiều luồng chỉ để tăng hit rate statement. Session còn giữ transaction, local cache và tài nguyên khác; đổi vòng đời như vậy có thể làm chi phí và rủi ro lớn hơn lợi ích.

## 6. Khi nào statement được giải phóng?

REUSE giữ statement trong executor để dùng lại, rồi giải phóng theo các điểm kết thúc hoặc flush thích hợp.

| Thao tác | Điều cần hiểu |
| --- | --- |
| `session.flushStatements()` | Với REUSE, có thể đóng các statement đang được giữ; không phải gửi một batch DML đang chờ |
| `session.commit()` | Có đường xử lý statement và transaction, làm thay đổi phạm vi tái sử dụng tiếp theo |
| `session.rollback()` | Kết thúc theo đường thất bại và xử lý tài nguyên liên quan |
| `session.close()` | Kết thúc phiên, giải phóng tài nguyên theo cấu hình |
| `session.clearCache()` | Xóa local cache; không phải lệnh tương đương đóng toàn bộ statement reuse |

Với REUSE, `flushStatements()` có thể trả danh sách BatchResult rỗng vì không có hàng chờ batch như BATCH. Danh sách rỗng không có nghĩa không statement nào từng được thực thi hoặc transaction đã commit.

Nếu gọi flush sau mỗi UPDATE, có thể làm mất chính phạm vi statement reuse đang muốn tận dụng. Chỉ flush tại ranh giới có lý do cụ thể.

Sau commit, cùng object session có thể được dùng tiếp nếu hợp đồng cho phép, nhưng các statement cần được chuẩn bị lại theo vòng đời đã bị làm sạch. Cách tổ chức dễ theo dõi vẫn là session ngắn theo đơn vị công việc.

## 7. REUSE khác local cache và second-level cache

| Cơ chế | Thứ được tái sử dụng | Có thể bỏ qua thực thi SELECT không? |
| --- | --- | --- |
| REUSE executor | JDBC statement phù hợp | Riêng reuse statement không làm điều đó |
| Local cache | Kết quả truy vấn trong phạm vi session theo cấu hình | Có thể |
| Second-level cache | Kết quả theo namespace hoặc cấu hình cache tương ứng | Có thể |
| Driver/server cache | Cơ chế statement hoặc plan riêng ở tầng dưới | Theo cách hoạt động của tầng đó |

Một SELECT gọi hai lần với cùng tham số có thể không gửi lần thứ hai tới JDBC vì local cache. Nếu chỉ nhìn log và thấy ít SELECT hơn, chưa thể kết luận đó là tác dụng của REUSE.

Ngược lại, REUSE có thể làm số lần `prepareStatement` giảm trong khi số lần execute vẫn không đổi. Đó mới là hiệu ứng chính cần đo.

`useCache = false` điều khiển việc dùng second-level cache cho statement phù hợp, không tự tắt local cache. Khi thiết kế một thử nghiệm REUSE, phải kiểm soát cả các tầng cache có thể làm mất lần thực thi cần quan sát.

## 8. REUSE không bảo đảm server chỉ parse một lần

Một lời gọi `Connection.prepareStatement(...)` có thể được driver xử lý theo nhiều cách. Driver có thể dùng prepared statement phía client, phía server hoặc có cơ chế cache riêng. Pool cũng có thể bọc thêm tầng tái sử dụng.

Vì vậy:

- Giảm số lần gọi API prepare không tự đồng nghĩa giảm cùng tỷ lệ số lần parse hoặc compile ở DB.
- Server execution plan còn phụ thuộc cấu hình và hành vi DB.
- Lợi ích thực tế có thể nhỏ nếu driver hoặc pool đã tối ưu phần tương tự.
- Tối ưu statement không giải quyết truy vấn scan quá nhiều hàng hoặc thiếu index.

Không dùng REUSE như một lời hứa chung rằng mọi truy vấn sẽ nhanh hơn. Chọn theo mẫu thao tác và đo trên tổ hợp driver, pool, DB thật.

Các thuộc tính gắn với JDBC statement như fetch size, timeout hoặc loại statement cũng cần được dùng nhất quán và kiểm chứng theo đường thực thi. Không mặc định mỗi mapper call luôn tạo một statement mới để áp lại mọi cấu hình theo cách của SIMPLE.

## 9. REUSE và Spring cần một phạm vi session đủ để tận dụng

Trong MyBatis-Spring, có thể cấu hình template dùng REUSE:

```java
SqlSessionTemplate template = new SqlSessionTemplate(
        sqlSessionFactory, ExecutorType.REUSE);
```

Template thường là bean được quản lý, không tạo lại mỗi request. Trong Spring Boot, cần xem cấu hình tích hợp hiện có trước khi khai báo thêm bean.

Khi có transaction Spring phù hợp bao quanh nhiều mapper call, các thao tác có thể đi qua session gắn với transaction đó và có phạm vi để reuse statement.

Nếu không có transaction chung, template có thể mở và giải phóng session theo từng lời gọi. Dùng cùng template singleton không có nghĩa có một PreparedStatement được giữ xuyên mọi request.

Không đổi executor type tùy tiện khi transaction đã có session gắn với cùng factory. MyBatis-Spring kiểm soát tính nhất quán của executor trong phạm vi đó và có thể từ chối việc đổi giữa chừng.

Không gọi commit hoặc close thủ công trên template để thử giải phóng statement. Quyền quản lý transaction và session thuộc cơ chế Spring đang sử dụng.

## 10. Đo đúng: prepare ít hơn, execute vẫn đủ

Một thử nghiệm có kiểm soát có thể dùng UPDATE cùng SQL trên nhiều ID riêng biệt trong một transaction không auto-commit.

| Đại lượng | SIMPLE trong trường hợp mẫu | REUSE trong trường hợp mẫu |
| --- | --- | --- |
| Số thao tác nghiệp vụ | N | N |
| Số lần thực thi UPDATE | N | N |
| Số lần chuẩn bị statement tại tầng JDBC quan sát được | Có thể gần N | Có thể gần 1 khi cùng SQL và không có điểm giải phóng giữa chừng |
| Số commit | Theo ranh giới đã chọn | Cùng ranh giới để so sánh công bằng |

Đây là kỳ vọng cho mẫu thử, không phải cam kết cho mọi driver hoặc plugin.

Có thể dùng wrapper DataSource/Connection trong kiểm thử để đếm các lời gọi prepare và execute. Cần tính các overload `prepareStatement` được dùng, nhất là khi có generated keys, và tách các truy vấn kiểm chứng ra khỏi số liệu workload.

Số lần gọi prepare quan sát qua wrapper chưa nhất thiết là số lần server parse. Nếu mục tiêu là chi phí phía DB, cần thêm số liệu phù hợp ở tầng đó.

### Tránh các sai lệch khi đo

- Hai phương án phải chạy cùng SQL, số thao tác và ranh giới commit.
- Dữ liệu fixture phải tương đương; không để lần thứ hai chỉ cập nhật lại cùng giá trị rồi so kết quả khác.
- Kiểm soát local cache và second-level cache nếu workload là SELECT.
- Quan sát cả thời gian, số execute, bộ nhớ và tài nguyên statement.
- Không kết luận từ một lượt chạy rất nhỏ khi chi phí khởi tạo và warm-up chiếm ưu thế.

Không cần viết một benchmark lớn nếu câu hỏi chỉ là code có dùng lại statement đúng phạm vi không. Một kiểm thử đếm hành vi có mục tiêu có thể trả lời câu hỏi đó.

## 11. Những mẫu làm lợi ích REUSE giảm đi

| Mẫu thực thi | Vì sao cần xem lại |
| --- | --- |
| Mỗi thao tác mở rồi đóng session riêng | Không có phạm vi reuse xuyên thao tác |
| SQL thay đổi ở gần mọi lần gọi | Ít statement được dùng lại |
| Flush liên tục dù không có lý do | Statement giữ lại bị giải phóng sớm |
| Nhiều SQL độc nhất trong session quá dài | Có thể giữ nhiều statement và tài nguyên |
| Chỉ một SELECT theo khóa | Có thể không có lần dùng lại nào |
| Mục tiêu là giảm round trip cho nhiều lần INSERT | REUSE vẫn thực thi từng thao tác; cần đánh giá BATCH hoặc SQL nhiều hàng riêng |

Một vòng lặp nhiều statement không tự là lý do chọn REUSE. Cần biết chúng có cùng SQL và cùng phạm vi tài nguyên hay không.

Nếu cân nhắc BATCH để giảm chi phí gửi thao tác, phải chấp nhận hợp đồng khác về thời điểm thực thi, lỗi và số hàng tác động. Không đổi executor rồi giữ nguyên mọi giả định của code SIMPLE/REUSE.

## 12. Kiểm thử các ranh giới quan trọng

| Trường hợp | Kỳ vọng |
| --- | --- |
| Cùng SQL, khác giá trị, cùng session | Giá trị được bind lại đúng, statement có thể dùng lại |
| SQL động đổi hình dạng | Không lẫn tham số hoặc điều kiện giữa các statement |
| Cùng SELECT nhưng khác tham số | Kết quả đúng, không nhầm statement reuse với result cache |
| Commit rồi thực hiện tiếp | Phạm vi statement được xử lý và chuẩn bị lại phù hợp |
| Flush tường minh | Không bị hiểu nhầm thành commit, tài nguyên reuse được giải phóng đúng |
| Lỗi UPDATE giữa transaction | Rollback và đóng tài nguyên đúng |
| Hai session độc lập | Không chia sẻ statement MyBatis theo cách không an toàn |
| Spring nhiều lời gọi | Executor và session phù hợp với transaction thực tế |

Một kiểm thử tốt vừa xác nhận số lần prepare giảm trong mẫu phù hợp, vừa xác nhận đủ số lần execute và đúng dữ liệu. Chỉ giảm số lời gọi DB mà không biết đó là cache hoặc lỗi bỏ thao tác sẽ không chứng minh REUSE đúng.

## 13. Những điểm cần nhớ

`ExecutorType.REUSE` tái sử dụng JDBC statement trong phạm vi session/executor khi SQL phù hợp. Nó bind lại giá trị và vẫn thực thi thao tác, khác với cache kết quả và khác với hàng chờ batch.

Chọn REUSE khi có nhiều thao tác cùng hình dạng SQL trong một phạm vi làm việc hợp lý. Giữ session ngắn, hiểu các điểm giải phóng statement và đo riêng prepare với execute để biết lợi ích thực tế mà không nhầm với cache hoặc tối ưu của driver.