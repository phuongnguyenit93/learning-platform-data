# Xóa cache cục bộ bằng clearCache

`SqlSession.clearCache()` xóa local cache của phiên đang được gọi. Nó hữu ích khi cần bỏ các kết quả đọc MyBatis đang giữ trong phiên, nhưng không phải một lệnh làm mới mọi dữ liệu của ứng dụng.

Để sử dụng đúng, cần phân biệt local cache, second-level cache và snapshot của giao dịch cơ sở dữ liệu. Xóa đúng một tầng không tự thay đổi hai tầng còn lại. `clearCache()` cũng không commit, rollback hoặc gửi các câu batch đang chờ đi thực thi.

## 1. Local cache giữ gì trong một SqlSession?

MyBatis sử dụng local cache để tái sử dụng kết quả đọc và hỗ trợ một số quá trình ánh xạ lồng nhau. Với cấu hình `localCacheScope = SESSION`, kết quả có thể được giữ trong phạm vi phiên, cho tới khi bị làm sạch theo cơ chế của MyBatis.

Một lần đọc tiếp theo có thể dùng kết quả đã có nếu khóa cache tương ứng giống nhau. Khóa không chỉ là ID bản ghi. Nó liên quan tới mapped statement, SQL cuối cùng, giá trị tham số, giới hạn kết quả và ngữ cảnh cấu hình phù hợp.

Ví dụ khái niệm:

```text
session A
  findById(10) -> gửi SELECT, nhận AccountRow
  findById(10) -> có thể dùng local cache
  clearCache()
  findById(10) -> không còn local entry của lần đọc trước
```

Một session B khác có local cache riêng. Gọi `clearCache()` trên A không xóa local cache của B.

```mermaid
flowchart LR
    A[SqlSession A] --> CA[Local cache A]
    B[SqlSession B] --> CB[Local cache B]
    A --> X[clearCache]
    X --> CA
    CA --> D[Truy vấn qua executor khi cache không đáp ứng]
    CB --> D
```

Đây là lý do không nên chia sẻ một raw `SqlSession` cho nhiều request hoặc nhiều luồng: cache chỉ là một phần trạng thái gắn với transaction và executor của phiên đó.

## 2. clearCache tác động ở phạm vi nào?

Cách gọi:

```java
session.clearCache();
```

Không có đối số ID vì phương thức này làm sạch local cache của phiên, không chỉ một object hoặc một statement cụ thể.

| Thành phần | Có bị clearCache của phiên xóa không? |
| --- | --- |
| Local cache thuộc executor của phiên hiện tại | Có, theo cơ chế MyBatis |
| Local cache của một session khác | Không |
| Second-level cache theo namespace | Không chỉ bằng lời gọi này |
| Cache ở Redis hoặc tầng service | Không |
| Bộ đệm của cơ sở dữ liệu | Không |
| Snapshot hiện tại của transaction | Không |
| Object Java mà caller đang giữ tham chiếu | Không tự sửa hoặc hủy |

`clearCache()` không gửi một câu SQL tới cơ sở dữ liệu chỉ để xóa dữ liệu cache local. Tác dụng của nó là bỏ trạng thái cache trong phiên hiện tại.

Phiên phải còn hoạt động theo hợp đồng sử dụng. Không giữ một session đã đóng rồi gọi clear như cách tái mở hoặc tái sử dụng nó.

## 3. Ví dụ đọc cùng object trong một phiên

Mapper:

```java
public interface AccountMapper {
    @Select("SELECT id, display_name FROM app_account WHERE id = #{id}")
    @Options(useCache = false)
    @Results(id = "accountRowMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    AccountRow findById(@Param("id") Long id);

    @Update("""
        UPDATE app_account
        SET display_name = #{displayName}
        WHERE id = #{id}
        """)
    int rename(
            @Param("id") Long id,
            @Param("displayName") String displayName);
}
```

Các annotation thuộc `org.apache.ibatis.annotations`. Ví dụ sử dụng Java 17 text block.

DTO:

```java
public class AccountRow {
    private Long id;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

Với local cache ở scope SESSION và không có thao tác làm sạch ở giữa:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);

    AccountRow first = mapper.findById(10L);
    AccountRow second = mapper.findById(10L);
}
```

Trong cơ chế local cache thông thường, hai kết quả có thể trỏ tới cùng object đã được đọc. Không nên sửa object đó rồi mặc định lần đọc sau trong cùng phiên sẽ là một bản mới từ cơ sở dữ liệu.

`@Options(useCache = false)` ở ví dụ chỉ loại statement khỏi việc sử dụng second-level cache phù hợp. Nó không tắt local cache, nên vẫn có thể quan sát việc tái sử dụng trong cùng phiên.

## 4. Object đã trả ra không tự thay đổi sau clearCache

Ví dụ:

```java
AccountRow first = mapper.findById(10L);
first.setDisplayName("Giá trị chỉ sửa trong bộ nhớ");

session.clearCache();
AccountRow reloaded = mapper.findById(10L);
```

`clearCache()` bỏ entry local, nhưng không sửa lại `first`. Caller vẫn đang giữ object đã bị thay đổi trong bộ nhớ.

MyBatis cũng không có dirty checking tự động chỉ vì một DTO được đọc trong session. Gọi setter không tạo UPDATE. Nếu chưa có statement ghi, giá trị trong cơ sở dữ liệu không tự đổi theo `first`.

Khi đọc lại, kết quả còn phụ thuộc second-level cache và transaction. Với ví dụ đã tắt second-level cache cho statement và không có thay đổi DB tương ứng, lần SELECT mới sẽ đọc theo dữ liệu nhìn thấy của transaction.

Một mô hình bất biến hoặc việc không sửa DTO đọc có thể giảm nhầm lẫn về tham chiếu. Tuy nhiên, `clearCache()` vẫn là thao tác quản lý cache, không phải cơ chế sao chép phòng vệ hoặc hoàn nguyên object.

## 5. Ví dụ hai session khi dữ liệu được cập nhật bên ngoài

Để quan sát rõ tác dụng của local cache, đặt các điều kiện thử nghiệm sau:

- Local cache scope là SESSION.
- SELECT không sử dụng second-level cache, như `@Options(useCache = false)` ở trên.
- Cơ sở dữ liệu sử dụng READ COMMITTED với khả năng nhìn thấy commit mới ở statement tiếp theo, chẳng hạn PostgreSQL trong cấu hình tương ứng.
- Có bản ghi ID 10 với tên ban đầu là `An`.
- Pool có đủ tài nguyên cho hai session lấy connection riêng.

Mã minh họa:

```java
try (SqlSession reader = sqlSessionFactory.openSession(
            TransactionIsolationLevel.READ_COMMITTED);
     SqlSession writer = sqlSessionFactory.openSession(false)) {

    AccountMapper readMapper = reader.getMapper(AccountMapper.class);
    AccountMapper writeMapper = writer.getMapper(AccountMapper.class);

    AccountRow before = readMapper.findById(10L);

    int rows = writeMapper.rename(10L, "An cập nhật");
    if (rows != 1) {
        writer.rollback();
        throw new IllegalStateException("Expected one updated row");
    }
    writer.commit();

    AccountRow cached = readMapper.findById(10L);
    assertEquals("An", cached.getDisplayName());

    reader.clearCache();

    AccountRow afterClear = readMapper.findById(10L);
    assertEquals("An cập nhật", afterClear.getDisplayName());
    assertEquals("An", before.getDisplayName());

    reader.rollback(true);
}
```

`SqlSession` và `TransactionIsolationLevel` thuộc `org.apache.ibatis.session`; các assertion là minh họa kiểm thử JUnit.

Diễn biến cần phân biệt:

1. Reader đọc và giữ kết quả trong local cache của nó.
2. Writer cập nhật rồi commit trên session khác.
3. Việc writer ghi không tự xóa local cache của reader.
4. Reader đọc cùng statement và tham số nên còn có thể dùng giá trị cũ.
5. `reader.clearCache()` bỏ kết quả local.
6. SELECT tiếp theo có thể thấy commit mới theo điều kiện isolation đã nêu.
7. Object `before` vẫn giữ dữ liệu ban đầu vì không bị clearCache sửa lại.

Ví dụ không áp dụng nguyên kết luận “chắc chắn thấy tên mới” cho mọi mức cô lập hoặc mọi hệ quản trị.

## 6. Vì sao đã clearCache mà vẫn đọc dữ liệu cũ?

### 6.1. Second-level cache vẫn có kết quả

Nếu SELECT được phép dùng second-level cache và namespace có cache phù hợp, bỏ local cache không bắt buộc executor phải truy cập cơ sở dữ liệu. Nó còn có thể nhận kết quả từ tầng cache đó.

Một phương thức dùng:

```java
@Options(useCache = false)
```

không dùng second-level cache theo chính sách statement, nhưng vẫn có local cache. Đây là hai công tắc ở hai tầng khác nhau.

### 6.2. Transaction tiếp tục nhìn snapshot cũ

Với isolation dựa trên một snapshot ổn định của transaction, SELECT gửi lại thật sự vẫn có thể nhìn cùng dữ liệu trước đó. `clearCache()` không kết thúc transaction và không yêu cầu cơ sở dữ liệu đổi snapshot.

Nếu nghiệp vụ cần một góc nhìn mới, phải thiết kế ranh giới transaction hoặc isolation phù hợp. Không gọi commit chỉ như một mẹo xóa cache, vì commit có ý nghĩa hoàn thành các thay đổi của đơn vị công việc.

### 6.3. Kết quả còn đi qua cache khác

Một service có thể trả dữ liệu từ cache ứng dụng trước khi gọi mapper, hoặc caller vẫn hiển thị object cũ đang giữ trong bộ nhớ. Xóa local cache không tác động các nguồn đó.

Khi chẩn đoán, kiểm tra câu SQL có thực sự được gửi không và kết quả người dùng đang xem được tạo từ lời gọi nào.

## 7. Các thao tác đã có cơ chế làm sạch local cache

MyBatis làm sạch local cache theo nhiều đường trong vòng đời executor, chẳng hạn các thao tác ghi qua phiên và việc hoàn thành transaction theo cơ chế tương ứng.

```java
AccountRow before = mapper.findById(10L);
mapper.rename(10L, "Tên mới");
AccountRow after = mapper.findById(10L);
```

Khi UPDATE được thực hiện qua cùng session theo cơ chế MyBatis thông thường, local cache được làm sạch. Không nhất thiết phải thêm `clearCache()` sau mọi lệnh ghi.

Nhưng UPDATE từ một session khác không làm sạch local cache của session đang đọc. Một raw JDBC statement đi ngoài executor cũng không tự được MyBatis nhận biết như một lệnh ghi của nó.

Commit và rollback có các hành vi quản lý cache gắn với transaction, nhưng không nên dùng chúng như những tên khác của clearCache. Chúng có trách nhiệm lớn hơn và còn phụ thuộc trạng thái cùng transaction factory.

## 8. Trường hợp phải phối hợp với raw JDBC

Trong mã legacy, có thể có một phần ghi trực tiếp qua connection của session. Ví dụ sau giả định:

- MyBatis thuần với JDBC transaction, không auto-commit.
- SELECT ở mapper không dùng second-level cache.
- Caller quản lý trọn đơn vị công việc và xử lý SQLException.

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.findById(10L);

        try (PreparedStatement statement = session.getConnection()
                .prepareStatement(
                    "UPDATE app_account SET display_name = ? WHERE id = ?")) {
            statement.setString(1, "Tên ghi qua JDBC");
            statement.setLong(2, 10L);
            statement.executeUpdate();
        }

        session.clearCache();
        AccountRow reloaded = mapper.findById(10L);

        session.commit(true);
    } catch (SQLException | RuntimeException failure) {
        session.rollback(true);
        throw failure;
    }
}
```

`PreparedStatement` và `SQLException` thuộc `java.sql`. Phương thức chứa ví dụ cần khai báo hoặc xử lý checked exception phù hợp.

Hai thao tác giải quyết hai việc khác nhau:

- `clearCache()` bỏ kết quả đọc MyBatis không biết đã bị raw JDBC làm lỗi thời.
- `commit(true)` yêu cầu hoàn thành transaction theo cơ chế force, vì thay đổi JDBC bên ngoài có thể không được MyBatis đánh dấu dirty như các statement ghi của nó.

Không đưa cách commit thủ công này vào session do Spring quản lý. Nếu có thể biểu diễn thao tác bằng mapper thông thường, cách đó thường làm ranh giới thực thi và cache rõ hơn.

## 9. clearCache không flush batch

Với `ExecutorType.BATCH`, một số câu ghi có thể đang chờ thực thi:

```java
session.insert("account.commands.insert", command);
session.clearCache();
```

Lời gọi clear không đồng nghĩa INSERT đã được gửi tới cơ sở dữ liệu. Muốn chủ động flush batch, dùng API tương ứng:

```java
List<BatchResult> results = session.flushStatements();
```

Flush vẫn không phải commit. Kết quả batch và lỗi JDBC có thời điểm riêng cần được xử lý theo đơn vị công việc.

Một SELECT sau đó có thể khiến batch executor flush các statement đang chờ trước khi đọc. Nếu quan sát thấy INSERT được thực thi sau clear rồi đọc, đừng kết luận clear là nguyên nhân flush; cần phân biệt các lời gọi executor thực sự tham gia.

## 10. So sánh với localCacheScope = STATEMENT

Cấu hình:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

làm phạm vi tái sử dụng local cache thu hẹp theo statement theo cơ chế MyBatis. Local cache vẫn có thể phục vụ các nhu cầu nội bộ trong quá trình xử lý statement; đây không phải việc xóa bỏ toàn bộ cơ chế local cache khỏi thư viện.

| Lựa chọn | Ý nghĩa |
| --- | --- |
| SESSION và gọi clear khi cần | Giữ lợi ích tái sử dụng trong phiên, có điểm làm sạch chủ động |
| STATEMENT | Không giữ kết quả local để tái sử dụng xuyên các statement theo cùng cách SESSION |
| `useCache = false` | Điều khiển second-level cache cho statement, không thay localCacheScope |
| `flushCache` của mapped statement | Chính sách flush ở mức statement, cần phân biệt với lời gọi clear local trực tiếp |

Chọn STATEMENT cho toàn factory có thể làm tăng số truy vấn so với SESSION. Không thay đổi chỉ để che một session có phạm vi quá dài hoặc một vòng đời tài nguyên chưa đúng.

Dù dùng STATEMENT, SELECT vẫn có thể chịu ảnh hưởng second-level cache hoặc snapshot giao dịch. Không xem đây là cấu hình bảo đảm mọi lần gọi thấy dữ liệu mới nhất đã commit ở mọi nơi.

## 11. Khi gọi qua SqlSessionTemplate

`SqlSessionTemplate.clearCache()` được chuyển tới session mà template lấy cho lời gọi đó. Trong một transaction Spring phù hợp, nó có thể tác động session đang được các mapper call sử dụng trong cùng phạm vi.

Nếu không có transaction bao quanh, mỗi lời gọi có thể có phạm vi session riêng. Một lệnh clear đứng giữa hai mapper call khi đó không có nghĩa nó tìm và xóa local cache của mọi session từng được template tạo.

Ví dụ khái niệm:

```text
không có transaction chung
  mapper.findById -> session 1, kết thúc lời gọi rồi giải phóng
  template.clearCache -> một phạm vi session cho lời gọi clear
  mapper.findById -> session khác
```

Không dùng template.clearCache để xóa local cache của những request khác. Nó cũng không xóa second-level cache toàn hệ thống.

Nếu cần phối hợp với JDBC trong ứng dụng Spring, dùng cơ chế truy cập dữ liệu tham gia cùng transaction và DataSource, rồi kiểm thử ranh giới cache rõ ràng. Không tự lấy raw session rồi commit thủ công để thay phần quản lý của Spring.

## 12. Kiểm thử tác dụng và giới hạn

| Ca kiểm thử | Kỳ vọng cần xác nhận |
| --- | --- |
| Đọc lặp trong cùng session, scope SESSION | Có thể tái sử dụng local result khi không có thao tác làm sạch |
| clear rồi đọc, L2 không tham gia | Một lần đọc mới không dùng entry local trước đó |
| Cập nhật từ session khác | Cache local của reader không tự bị xóa |
| READ COMMITTED trong môi trường đã chọn | Đọc sau clear thấy commit mới theo quy tắc DB |
| Snapshot transaction ổn định | Clear không ép đổi snapshot |
| Object đã được caller sửa | Clear không hoàn nguyên object đó |
| UPDATE qua cùng MyBatis session | Cơ chế làm sạch local của câu ghi hoạt động |
| Raw JDBC trong cùng transaction | Clear và hoàn thành transaction được điều phối đúng |
| Batch | Clear không được coi là flush hoặc commit |
| Template với và không có transaction | Lời gọi tác động đúng phạm vi session thực tế |

Nên kiểm tra cả dữ liệu và số statement thực sự gửi tới cơ sở dữ liệu. Một lần đọc trả cùng giá trị có thể do cache hoặc do DB vẫn trả cùng dữ liệu; chỉ nhìn giá trị chưa đủ phân biệt.

Không khẳng định clear đã thành công chỉ từ việc object Java mới có địa chỉ khác. Điều cần kiểm chứng là nguồn đọc và dữ liệu theo hợp đồng mong muốn, đặc biệt khi còn có TypeHandler, mapper plugin hoặc các tầng cache khác.

## 13. Khi nào nên dùng và khi nào nên xem lại thiết kế?

`clearCache()` hợp lý khi có một điểm rõ ràng mà local result không còn nên được dùng, chẳng hạn sau một thay đổi raw JDBC đã được thiết kế trong cùng đơn vị công việc, hoặc trong một kiểm thử chủ động tách hai lần đọc.

Nếu phải gọi clear trước mọi SELECT, hãy kiểm tra:

- Session có đang sống quá lâu hoặc bị chia sẻ sai phạm vi không?
- Có đang sửa DTO đọc rồi dựa vào cache như một identity map có dirty checking không?
- Có nhiều đường ghi đi ngoài MyBatis mà không có quy tắc đồng bộ không?
- Yêu cầu đọc thực tế liên quan tới isolation hoặc second-level cache thay vì local cache không?
- `localCacheScope` nào phù hợp với đặc điểm truy cập dữ liệu của module?

Việc làm sạch liên tục có thể bỏ đi lợi ích tái sử dụng và che nguyên nhân của dữ liệu cũ. Chọn đúng vòng đời session thường quan trọng hơn việc thêm clear ở nhiều nơi.

## 14. Những điểm cần nhớ

`clearCache()` chỉ làm sạch local cache của phiên hiện tại. Nó không commit, rollback, flush batch, xóa cache ngoài phiên hoặc thay đổi snapshot giao dịch.

Khi cần đọc lại dữ liệu, xác định đầy đủ đường đi của kết quả: local cache, second-level cache, cơ sở dữ liệu và object caller đang giữ. Dùng clear tại ranh giới có chủ đích, đồng thời kiểm thử điều kiện isolation và vòng đời session để biết lần đọc tiếp theo thực sự có ý nghĩa gì.