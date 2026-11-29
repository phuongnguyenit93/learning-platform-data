# Cấu hình thực thi bằng @Options

`@Select`, `@Insert`, `@Update` và `@Delete` mô tả SQL mà Mapper sẽ chạy. `@Options` bổ sung metadata cho cách MyBatis thực thi statement đó: sử dụng loại JDBC statement nào, đặt timeout hoặc fetch size ra sao, có lấy generated keys không, và áp dụng chính sách cache nào.

Một câu SQL đúng vẫn có thể được thực thi không phù hợp nếu cấu hình sai. Ví dụ `fetchSize` không giới hạn số hàng như `LIMIT`; `useCache = false` không tắt mọi cache; còn ID được gán sau INSERT không chứng minh giao dịch đã commit. Hiểu đúng phạm vi của từng tùy chọn giúp tránh các giả định đó.

Bài học dùng Java 17 và các annotation thuộc `org.apache.ibatis.annotations`. Một số tùy chọn có hành vi phụ thuộc JDBC driver, hệ quản trị hoặc phiên bản MyBatis; ví dụ cần được kiểm thử với cấu hình thực tế của ứng dụng.

## 1. @Options nằm ở đâu trong quá trình thực thi?

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(timeout = 5, fetchSize = 100)
AccountRow findById(@Param("id") Long id);
```

Ở đây:

- `@Select` cung cấp nội dung SQL.
- `@Param` đặt tên tham số được bind.
- `@Options` cấu hình statement gắn với phương thức đó.
- Kiểu trả về và result mapping quyết định cách chuyển dữ liệu sang Java.

```mermaid
flowchart LR
    A[Mapper method] --> B[SQL và tham số]
    A --> C[Options của statement]
    B --> D[JDBC Statement]
    C --> D
    D --> E[JDBC driver và cơ sở dữ liệu]
    E --> F[Kết quả hoặc số hàng tác động]
```

`@Options` không mở giao dịch, không chọn `ExecutorType` của `SqlSession`, không tạo thread và không thay thế cấu hình connection pool.

Ví dụ có thể được khai báo trong một mapper đã đăng ký bằng MyBatis thuần, `@Mapper`, hoặc `@MapperScan` tùy cách tích hợp. Annotation chỉ có tác dụng khi phương thức đi qua mapper proxy do MyBatis quản lý.

## 2. Các thuộc tính chính

| Thuộc tính | Vai trò | Giá trị mặc định của annotation |
| --- | --- | --- |
| `statementType` | Chọn `STATEMENT`, `PREPARED` hoặc `CALLABLE` | `PREPARED` |
| `resultSetType` | Yêu cầu dạng ResultSet, chẳng hạn chỉ tiến tới | `DEFAULT` |
| `fetchSize` | Gợi ý số hàng driver lấy mỗi lần | `-1` |
| `timeout` | Statement timeout, đơn vị giây | `-1` |
| `useCache` | Cho phép statement đọc sử dụng second-level cache khi có cấu hình phù hợp | `true` |
| `flushCache` | Quy định có làm mất hiệu lực cache khi chạy statement hay không | `DEFAULT` |
| `useGeneratedKeys` | Bật lấy generated keys thông qua JDBC | `false` |
| `keyProperty` | Thuộc tính Java nhận generated key | Chuỗi rỗng |
| `keyColumn` | Cột khóa phía cơ sở dữ liệu | Chuỗi rỗng |
| `resultSets` | Đặt tên các result set cho cấu hình nhiều tập kết quả | Chuỗi rỗng |
| `databaseId` | Chọn cấu hình annotation theo database ID ở phiên bản hỗ trợ | Chuỗi rỗng |

Phải phân biệt giá trị mặc định khai báo trong annotation với giá trị cuối cùng khi MyBatis kết hợp nó cùng cấu hình chung và loại statement.

Ví dụ `timeout = -1` không có nghĩa statement bị giới hạn âm một giây; thông thường đó là trạng thái không đặt một timeout riêng ở annotation để cấu hình thích hợp ở tầng dưới được áp dụng. `resultSetType = DEFAULT` không phải yêu cầu một kiểu JDBC ResultSet tên DEFAULT.

### Sự hiện diện của @Options có thể thay đổi giá trị mặc định

Không nên nghĩ rằng một thuộc tính không viết ra sẽ luôn kế thừa cấu hình chung. Annotation Java luôn có giá trị cho các thuộc tính có default.

Một trường hợp đáng chú ý là generated keys: khi không có `@Options`, MyBatis có thể dùng cấu hình `useGeneratedKeys` chung cho INSERT. Khi có `@Options`, giá trị `useGeneratedKeys` của annotation là `false` nếu không được chỉ định. Vì thế, thêm `@Options(timeout = 5)` vào INSERT có thể làm thay đổi hành vi lấy khóa so với trước.

Nếu INSERT cần nhận khóa, hãy ghi rõ hợp đồng đó cùng các tùy chọn khác:

```java
@Options(
    timeout = 5,
    useGeneratedKeys = true,
    keyProperty = "id",
    keyColumn = "id"
)
```

## 3. statementType: cách tạo JDBC statement

### 3.1. PREPARED là lựa chọn thông thường

```java
@Select("SELECT id, email FROM app_account WHERE email = #{email}")
@Options(statementType = StatementType.PREPARED)
AccountRow findByEmail(@Param("email") String email);
```

`StatementType` thuộc package `org.apache.ibatis.mapping`.

Với `PREPARED`, MyBatis sử dụng `PreparedStatement` và bind các giá trị của `#{...}` qua JDBC. Đây là lựa chọn mặc định và phù hợp cho SQL có tham số dữ liệu.

Ghi rõ `PREPARED` có thể giúp diễn đạt ý định, nhưng không cần lặp lại ở mọi phương thức nếu dự án đang dùng mặc định đó.

### 3.2. STATEMENT không phải nút tối ưu cho SQL thông thường

`STATEMENT` sử dụng JDBC `Statement`. Không chuyển một câu SQL chứa `#{...}` từ `PREPARED` sang `STATEMENT` rồi kỳ vọng việc bind vẫn diễn ra như cũ. Cơ chế statement khác nhau và `Statement` không có hợp đồng bind tham số như `PreparedStatement`.

Đặc biệt, không thay placeholder bằng `${...}` để bù lại sự thay đổi đó. `${...}` chèn văn bản vào SQL, còn `#{...}` bind giá trị. Việc chọn statement type phải xuất phát từ yêu cầu kỹ thuật cụ thể, không từ suy đoán rằng `STATEMENT` luôn nhanh hơn.

### 3.3. CALLABLE dành cho thủ tục hoặc hàm theo cơ chế JDBC

`CALLABLE` yêu cầu `CallableStatement`, thường dùng khi gọi stored procedure. Khi đó cấu hình tham số có thể cần `mode=IN`, `mode=OUT`, `mode=INOUT`, cùng `jdbcType` phù hợp.

Chỉ đặt `statementType = CALLABLE` không tự khai báo các tham số OUT, không tự sửa cú pháp gọi procedure và không tự ánh xạ nhiều result set. Cần thiết kế đầy đủ SQL gọi, parameter mapping và result mapping theo JDBC driver đang sử dụng.

Với tham số OUT, đối tượng nhận giá trị phải có khả năng được gán phù hợp; một record bất biến không tự trở thành nơi chứa OUT parameter có thể sửa.

## 4. resultSetType: đặc tính duyệt kết quả

Các lựa chọn thường gặp:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `DEFAULT` | Không ấn định một lựa chọn riêng tại annotation; MyBatis áp dụng cách giải quyết mặc định tương ứng |
| `FORWARD_ONLY` | Duyệt kết quả theo chiều tiến |
| `SCROLL_INSENSITIVE` | Yêu cầu ResultSet có thể cuộn, thường không nhạy với thay đổi dữ liệu sau khi tạo |
| `SCROLL_SENSITIVE` | Yêu cầu ResultSet có thể cuộn và có độ nhạy với thay đổi theo hỗ trợ của driver |

Ví dụ:

```java
@Select("SELECT id, email FROM app_account ORDER BY id")
@Options(
    resultSetType = ResultSetType.FORWARD_ONLY,
    fetchSize = 200
)
List<AccountRow> findAllOrdered();
```

`ResultSetType` thuộc `org.apache.ibatis.mapping`.

Hỗ trợ thực tế không đồng nhất giữa các driver. Không chọn một kiểu cuộn chỉ để “an toàn hơn”; nó có thể không được hỗ trợ hoặc dẫn tới nhiều dữ liệu được giữ ở phía client.

Kiểu ResultSet không thay thế `ORDER BY`. `FORWARD_ONLY` chỉ nói về cách duyệt, không bảo đảm các hàng có thứ tự ổn định.

## 5. fetchSize là gợi ý cho driver

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE id > #{afterId}
    ORDER BY id
    """)
@Options(fetchSize = 500)
List<AccountRow> findAfter(@Param("afterId") Long afterId);
```

`fetchSize = 500` không có nghĩa phương thức trả tối đa 500 hàng. SQL trên vẫn có thể trả hàng triệu hàng nếu điều kiện phù hợp. Giá trị đó là gợi ý để driver quyết định cách lấy dữ liệu từ cơ sở dữ liệu.

Phân biệt ba vấn đề:

| Cơ chế | Điều được kiểm soát |
| --- | --- |
| `fetchSize` | Cách driver lấy hoặc đệm hàng, nếu driver tôn trọng gợi ý |
| `LIMIT`, `FETCH FIRST` hoặc cú pháp tương ứng | Số hàng được SQL cho phép trả về |
| `Cursor` hoặc `ResultHandler` | Cách ứng dụng tiêu thụ kết quả mà không nhất thiết xây toàn bộ một List |

Nếu mapper trả `List<AccountRow>`, MyBatis vẫn phải tạo danh sách các object trả về. Tối ưu fetch size có thể tác động bộ đệm JDBC hoặc số lượt lấy dữ liệu, nhưng không làm bộ nhớ của danh sách kết quả trở thành hằng số.

### Kết hợp với Cursor

```java
@Select("SELECT id, email FROM app_account ORDER BY id")
@Options(
    fetchSize = 500,
    resultSetType = ResultSetType.FORWARD_ONLY
)
Cursor<AccountRow> scanAll();
```

`Cursor` thuộc `org.apache.ibatis.cursor`. Với MyBatis thuần:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);
    try (Cursor<AccountRow> cursor = mapper.scanAll()) {
        for (AccountRow row : cursor) {
            exportRow(row);
        }
    }
}
```

Phải tiêu thụ cursor khi session và tài nguyên liên quan còn mở. Trả cursor ra khỏi một phạm vi đã đóng session không phải cách streaming hợp lệ.

Một số driver chỉ thật sự lấy dữ liệu dần khi có thêm điều kiện như cấu hình kết nối, trạng thái giao dịch hoặc chế độ cursor phù hợp. Hãy đo trên driver triển khai thay vì xem một giá trị fetch size dương là bảo đảm streaming.

Các giá trị âm đặc biệt mà một số driver sử dụng là quy ước riêng. Không mang một giá trị như vậy sang hệ quản trị khác mà không kiểm tra tài liệu và hành vi thực tế.

## 6. timeout tính bằng giây

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE enabled = #{enabled}
    ORDER BY id
    """)
@Options(timeout = 3)
List<AccountRow> findEnabled(@Param("enabled") boolean enabled);
```

`timeout = 3` yêu cầu statement timeout ở mức JDBC là ba giây, trong phạm vi driver hỗ trợ. Nó không có nghĩa toàn bộ request HTTP bị giới hạn ba giây.

Một lời gọi còn có thể mất thời gian ở các giai đoạn khác:

- Chờ lấy connection từ pool.
- Thực thi SQL, chờ khóa hoặc chờ tài nguyên cơ sở dữ liệu.
- Truyền và ánh xạ kết quả.
- Xử lý dữ liệu ở Java sau khi truy vấn.

Các timeout của connection pool, socket, giao dịch và statement có vai trò riêng. Timeout giao dịch còn có thể giới hạn thời gian statement được phép dùng, tùy cơ chế tích hợp.

Nếu statement timeout, ứng dụng cần xử lý exception và trạng thái giao dịch theo cơ chế đang dùng. `@Options(timeout = ...)` không phải một cam kết độc lập rằng mọi thay đổi trước đó trong giao dịch đều đã rollback.

Không dùng việc tăng timeout như thay thế cho việc kiểm tra execution plan, index, số hàng đọc và điều kiện lọc. Timeout cho biết một giới hạn vận hành; nó không làm truy vấn hiệu quả hơn.

## 7. useCache: chỉ một phần của hệ thống cache

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(useCache = false)
AccountRow findByIdWithoutSecondLevelCache(@Param("id") Long id);
```

`useCache = false` không tương đương “bỏ qua mọi cache và chắc chắn đọc lại cơ sở dữ liệu”. MyBatis có ít nhất hai phạm vi cần phân biệt:

| Phạm vi | Đặc điểm | Quan hệ với useCache |
| --- | --- | --- |
| Local cache | Gắn với SqlSession, chịu ảnh hưởng `localCacheScope` và các thao tác làm sạch cache | Không bị tắt chỉ bởi `useCache = false` |
| Second-level cache | Theo namespace hoặc cấu hình tham chiếu cache, cần được bật phù hợp | Statement đọc có thể tham gia khi `useCache = true` |

Muốn second-level cache có tác dụng, namespace phải có cache hoặc tham chiếu cache thích hợp, cơ chế cache chung phải cho phép và giao dịch phải đi tới trạng thái phù hợp. Chỉ đặt `useCache = true` trên một SELECT không tạo ra cache mới.

Nếu yêu cầu là một lần đọc nhất định phải phản ánh dữ liệu hiện tại, cần đánh giá cả local cache, second-level cache, session đang dùng và mức cô lập giao dịch của cơ sở dữ liệu. Ngay cả truy vấn thực sự gửi đến cơ sở dữ liệu vẫn có thể nhìn thấy snapshot theo transaction isolation.

Không tự động kết luận rằng một lần đọc cũ là do result mapping. Hãy xem log SQL để xác định statement có thực thi hay kết quả đến từ một phạm vi cache.

## 8. flushCache điều khiển việc làm mất hiệu lực cache

`flushCache` sử dụng enum `Options.FlushCachePolicy`:

| Giá trị | Cách diễn giải |
| --- | --- |
| `DEFAULT` | Dùng chính sách mặc định theo loại statement |
| `TRUE` | Yêu cầu flush cache khi statement thực thi theo cơ chế MyBatis |
| `FALSE` | Không yêu cầu flush từ chính sách statement này |

Mặc định thường gặp là SELECT không yêu cầu flush, còn INSERT, UPDATE và DELETE yêu cầu flush. Trong môi trường có second-level cache, chính sách này giúp các câu ghi làm mất hiệu lực dữ liệu đọc được cache trong phạm vi liên quan.

Một SELECT cần yêu cầu làm sạch cache có thể khai báo:

```java
@Select("SELECT id, email FROM app_account WHERE id = #{id}")
@Options(
    useCache = false,
    flushCache = Options.FlushCachePolicy.TRUE
)
AccountRow reloadById(@Param("id") Long id);
```

Đoạn này thể hiện hai ý định khác nhau: không dùng second-level cache cho statement đọc, và yêu cầu flush cache theo cơ chế statement. Tuy nhiên, việc đọc vẫn tuân theo snapshot của giao dịch và khả năng của cơ sở dữ liệu.

### Cẩn thận khi tắt flush trên câu ghi

```java
@Update("UPDATE app_account SET email = #{email} WHERE id = #{id}")
@Options(flushCache = Options.FlushCachePolicy.FALSE)
int updateEmail(
        @Param("id") Long id,
        @Param("email") String email);
```

Nếu các SELECT liên quan dùng second-level cache, việc chủ động tắt flush có thể khiến dữ liệu cũ còn được sử dụng. Chỉ làm vậy khi đã có một thiết kế đồng bộ cache rõ ràng và kiểm thử chứng minh hành vi đúng.

Ngoài ra, các đường cập nhật của MyBatis còn có cơ chế làm sạch local cache của executor. Vì vậy, `flushCache = FALSE` không nên được hiểu là yêu cầu “giữ nguyên tất cả cache ở mọi tầng bất chấp thao tác ghi”.

Cache của ứng dụng bên ngoài MyBatis, chẳng hạn Redis hoặc bộ nhớ do service tự quản lý, không tự bị xóa chỉ vì `flushCache = TRUE`.

## 9. useGeneratedKeys, keyProperty và keyColumn

Một cách dùng phổ biến của `@Options` là nhận khóa sau INSERT:

```java
@Insert("""
    INSERT INTO app_account (email, display_name)
    VALUES (#{account.email}, #{account.displayName})
    """)
@Options(
    useGeneratedKeys = true,
    keyProperty = "account.id",
    keyColumn = "id"
)
int insert(@Param("account") NewAccountCommand account);
```

Đối tượng tham số:

```java
public class NewAccountCommand {
    private Long id;
    private final String email;
    private final String displayName;

    public NewAccountCommand(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

Các thuộc tính mang ba ý nghĩa khác nhau:

- `useGeneratedKeys` yêu cầu MyBatis dùng cơ chế JDBC generated keys.
- `keyProperty` là đường dẫn thuộc tính Java cần nhận khóa.
- `keyColumn` là tên cột khóa ở phía cơ sở dữ liệu.

Vì tham số được đặt tên `account`, đường dẫn nhận khóa là `account.id`. Nếu phương thức chỉ nhận một JavaBean không có `@Param`, có thể dùng `keyProperty = "id"` cùng các placeholder trực tiếp như `#{email}`.

Sau lời gọi:

```java
NewAccountCommand command = new NewAccountCommand("an@example.com", "An");
int rows = mapper.insert(command);
Long id = command.getId();
```

`rows` là số hàng tác động trong cách thực thi DML thông thường, không phải khóa. Khóa được ghi vào `command.id`.

### Các giới hạn cần kiểm tra

1. Cơ sở dữ liệu phải thực sự sinh khóa theo schema đang dùng.
2. Driver phải hỗ trợ cách lấy khóa của statement đó.
3. Thuộc tính nhận khóa phải ghi được và có kiểu tương thích.
4. Với INSERT nhiều hàng hoặc batch, cần xác nhận số lượng và thứ tự khóa trả về.
5. Object có ID sau INSERT vẫn có thể thuộc một giao dịch chưa commit hoặc sẽ rollback.

Với khóa ghép hoặc nhiều cột sinh ra, cấu hình có thể cần nhiều tên property và column tương ứng; phải kiểm tra hợp đồng driver thay vì giả định thứ tự cột. Nếu dùng `@SelectKey` làm chiến lược sinh hoặc lấy khóa, hãy chọn một chiến lược rõ ràng thay vì trộn nhiều cơ chế và kỳ vọng chúng cùng chạy theo thứ tự tự suy đoán.

Trong batch executor, thời điểm thực thi và gán generated keys có thể gắn với flush batch. Không đọc ID ngay sau mỗi lần gọi mapper rồi mặc định khóa đã được cấp.

## 10. resultSets dùng cho nhiều tập kết quả

Một stored procedure có thể trả về nhiều ResultSet. `resultSets` cung cấp tên logic cho các tập kết quả đó để cấu hình ánh xạ tham chiếu phù hợp, ví dụ một tập cha và một tập con.

```java
@Options(
    statementType = StatementType.CALLABLE,
    resultSets = "accounts,profiles"
)
```

Đây chỉ là phần cấu hình thực thi, chưa phải một ví dụ gọi procedure hoàn chỉnh. Muốn sử dụng phải có đồng thời:

- SQL gọi đúng procedure.
- Driver hỗ trợ nhiều tập kết quả theo cách được dùng.
- Tham số IN, OUT hoặc INOUT đầy đủ.
- Result map mô tả quan hệ giữa các tập kết quả nếu có.

`resultSets` không đổi một danh sách phẳng thành hai collection, không tự đoán cột khóa nối và không thay thế `@ResultMap` hoặc định nghĩa result map trong XML.

Với quan hệ nhiều tập kết quả phức tạp, XML thường giúp thể hiện các tên result set, cột liên kết và kiểu đích rõ hơn so với một cụm annotation dài.

## 11. databaseId và cấu hình theo hệ quản trị

Ở các phiên bản hỗ trợ, thuộc tính `databaseId` cho phép lựa chọn cấu hình annotation tương ứng database ID mà MyBatis đã xác định.

Giá trị này phải khớp với database ID trong cấu hình, thường được cung cấp thông qua `DatabaseIdProvider` hoặc cấu hình tương đương. Nó không phải tên DataSource và không tự chuyển connection đang dùng sang một cơ sở dữ liệu khác.

`databaseId` trên `@Options` cũng không tự đổi dialect SQL. Nếu SQL khác nhau giữa các hệ quản trị, cần một chiến lược khai báo SQL tương ứng; options chỉ là phần metadata đi kèm.

Khi có nhiều biến thể annotation, kiểm tra đúng phiên bản MyBatis, quy tắc chọn biến thể phù hợp và cấu hình mặc định cho các môi trường còn lại. Không thêm database ID theo tên suy đoán như tên sản phẩm hiển thị trong log rồi trông đợi luôn khớp.

## 12. Kết hợp tùy chọn theo mục tiêu

Không nên đặt mọi thuộc tính lên mọi phương thức. Hãy chọn những tùy chọn giải quyết một yêu cầu cụ thể.

| Mục tiêu | Cấu hình khởi đầu cần cân nhắc | Điều vẫn phải giải quyết riêng |
| --- | --- | --- |
| Nhận ID sau INSERT | `useGeneratedKeys`, `keyProperty`, `keyColumn` | Schema sinh khóa, driver, commit và khả năng gán thuộc tính |
| Giới hạn statement chạy lâu | `timeout` | Timeout pool, network, giao dịch và hiệu quả SQL |
| Đọc tập kết quả lớn | `fetchSize`, `FORWARD_ONLY` | Cursor hoặc handler, vòng đời session, cấu hình driver và phân trang |
| Không dùng second-level cache cho một SELECT | `useCache = false` | Local cache và snapshot giao dịch |
| Làm mất hiệu lực cache khi statement chạy | `flushCache` | Phạm vi namespace, cache ngoài MyBatis và kết quả giao dịch |
| Gọi stored procedure | `CALLABLE`, có thể có `resultSets` | Cú pháp gọi, tham số và result mapping |

Ví dụ một phương thức xuất dữ liệu có thể bắt đầu bằng:

```java
@Select("""
    SELECT id, email
    FROM app_account
    WHERE id > #{afterId}
    ORDER BY id
    """)
@Options(
    statementType = StatementType.PREPARED,
    resultSetType = ResultSetType.FORWARD_ONLY,
    fetchSize = 500,
    timeout = 30,
    useCache = false
)
Cursor<AccountRow> exportAfter(@Param("afterId") Long afterId);
```

Đây là một điểm bắt đầu để đo, không phải cấu hình tối ưu cho mọi hệ quản trị. Cần kiểm tra thời gian giữ connection, lượng dữ liệu, cách tiêu thụ cursor và các yêu cầu nhất quán trong giao dịch.

Nếu `AccountRow` là JavaBean có thuộc tính `id` và `email` phù hợp, MyBatis có thể ánh xạ các cột cùng tên; nếu là record hoặc có quy tắc khác, bổ sung result mapping phù hợp với kiểu Java và phiên bản đang dùng.

## 13. Kiểm thử theo hiệu ứng cần đạt

Một annotation có cú pháp hợp lệ chưa chứng minh driver thực hiện đúng mong muốn. Kiểm thử nên quan sát tác dụng cụ thể.

| Tùy chọn | Cách kiểm chứng có ý nghĩa |
| --- | --- |
| Generated keys | ID được gán đúng object, đọc lại đúng hàng, rollback không bị hiểu nhầm là commit |
| Timeout | Truy vấn thử nghiệm vượt giới hạn gây lỗi theo cơ chế driver và giao dịch đúng kỳ vọng |
| Fetch size | Đo bộ nhớ, thời gian và hành vi driver khi đọc lượng dữ liệu đại diện |
| Cursor | Dữ liệu được tiêu thụ khi session mở; tài nguyên được đóng khi hoàn tất hoặc lỗi |
| useCache | Có hoặc không có lần gửi SQL trong từng phạm vi cache đã thiết kế |
| flushCache | Sau ghi, điểm đọc sử dụng cache không nhận dữ liệu cũ ngoài hợp đồng |
| Callable và resultSets | Đủ tham số OUT, đủ tập kết quả, liên kết cha-con đúng |
| databaseId | Từng cấu hình môi trường chọn đúng biến thể metadata |

Với cache, nên tách kiểm thử cùng session và khác session để biết mình đang quan sát local cache hay second-level cache. Cũng cần kiểm soát ranh giới commit, vì trạng thái giao dịch ảnh hưởng việc công bố hoặc làm mất hiệu lực dữ liệu cache.

Với timeout, không tạo một ca kiểm thử chỉ mong phương thức Java kết thúc trong một khoảng thời gian tuyệt đối rất hẹp. Độ chính xác và cách hủy statement phụ thuộc driver; kiểm thử nên xác nhận loại hành vi cần thiết cùng biên thời gian hợp lý của môi trường đó.

Với batch, kiểm tra kết quả sau flush hoặc commit, không chỉ giá trị trả ngay từ từng phương thức mapper.

## 14. Các lỗi diễn giải thường gặp

| Diễn giải sai | Cách hiểu đúng |
| --- | --- |
| `fetchSize = 100` chỉ trả 100 hàng | Đây là gợi ý fetch cho driver; số hàng do SQL và cách đọc quyết định |
| `useCache = false` luôn đọc mới từ DB | Không tự tắt local cache; còn có transaction isolation |
| `flushCache = true` xóa mọi cache của ứng dụng | Chỉ tác động theo cơ chế cache của MyBatis trong phạm vi liên quan |
| `timeout = 5` giới hạn toàn bộ API trong năm giây | Đây là statement timeout ở tầng JDBC, không phải deadline toàn request |
| `useGeneratedKeys = true` làm insert trả ID | ID được gán qua keyProperty; DML thông thường vẫn trả số hàng tác động |
| Có ID nghĩa là dữ liệu đã commit | ID có thể được cấp trước commit và còn trên object sau rollback |
| `FORWARD_ONLY` tự sắp xếp theo khóa chính | Thứ tự dữ liệu phải được thể hiện bằng ORDER BY |
| `@Options` bật batch | ExecutorType của session hoặc tích hợp quyết định batch |
| Thêm một options không ảnh hưởng options khác | Giá trị mặc định của annotation cũng có thể tham gia cấu hình statement |

## 15. Những điểm cần nhớ

`@Options` cấu hình cách một statement được thực thi, không thay đổi trách nhiệm viết SQL và quản lý giao dịch của ứng dụng. Hãy đọc từng tùy chọn theo đúng tầng tác động: JDBC statement, ResultSet, generated keys hoặc cache MyBatis.

Với các phương thức thông thường, mặc định `PREPARED` và cấu hình tối thiểu thường đủ. Khi có yêu cầu cụ thể về khóa sinh ra, đọc lượng lớn dữ liệu, giới hạn thời gian hoặc cache, hãy khai báo rõ ý định, rồi kiểm thử trên đúng driver và cách quản lý session mà ứng dụng sử dụng.