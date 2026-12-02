# Giới hạn diễn giải giá trị trả về trước khi batch được flush

Trong `ExecutorType.BATCH`, một lời gọi `insert`, `update` hoặc `delete` có thể mới đưa thao tác vào hàng chờ. Giá trị trả về ngay từ lời gọi không phải số hàng mà cơ sở dữ liệu đã xử lý thành công cho thao tác đó.

Điều này ảnh hưởng trực tiếp tới các kiểm tra như `rows == 1`, các mapper trả boolean và việc đọc generated key ngay sau INSERT. Muốn kết luận về thực thi batch, cần đợi tới khi batch được thực thi và đọc kết quả tương ứng. Muốn kết luận về việc lưu giao dịch, còn phải phân biệt thêm commit.

## 1. Ba loại kết luận có thời điểm khác nhau

| Kết luận | Thời điểm có thể đánh giá |
| --- | --- |
| Thao tác đã được MyBatis nhận để xếp batch | Sau mapper call thành công theo cơ chế batch |
| Statement đã thực thi và có kết quả JDBC | Khi batch tương ứng được flush hoặc thực thi ở một điểm liên quan |
| Thay đổi đã được hoàn thành theo transaction | Sau ranh giới commit phù hợp, với khả năng xử lý lỗi của cơ chế đang dùng |

```mermaid
flowchart LR
    A[Mapper call] --> B[Đang chờ batch]
    B --> C[Flush hoặc điểm thực thi liên quan]
    C --> D[Kết quả JDBC]
    D --> E[Kiểm tra hợp đồng]
    E --> F[Commit hoặc rollback]
```

Không dùng một giá trị xuất hiện ở tầng đầu để khẳng định trạng thái ở tầng cuối.

## 2. int trả ngay không phải update count cuối cùng

Mapper:

```java
public interface AccountMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    int insert(NewAccount account);
}
```

Trong SIMPLE hoặc REUSE, kiểu `int` thường biểu diễn số hàng tác động của lần thực thi DML. Trong BATCH, MyBatis có thể trả một giá trị nội bộ của batch executor khi thao tác được xếp hàng.

```java
int value = mapper.insert(account);
```

Không suy ra:

```java
if (value == 1) {
    // Bản ghi chắc chắn đã được INSERT thành công.
}
```

và cũng không suy ra:

```java
if (value < 0) {
    // DB chắc chắn đã từ chối bản ghi.
}
```

Giá trị đặc biệt của implementation không phải hợp đồng nghiệp vụ để đếm thành công. Không viết code so sánh với một con số sentinel cụ thể rồi dùng nó thay update counts sau flush.

Ngay cả khi một số statement trước đó đã được flush, lời gọi mới hiện tại vẫn cần được hiểu theo chế độ batch của nó. Trạng thái của lô trước không biến giá trị trả ngay của lô sau thành số đếm DB.

## 3. Kiểu trả về boolean, long hoặc void không loại bỏ giới hạn

MyBatis có thể chuyển kết quả DML sang kiểu trả về phương thức theo quy tắc tương ứng. Nếu nguồn kết quả hiện tại là giá trị batch nội bộ, đổi kiểu không làm DB đã thực thi sớm hơn.

| Kiểu trả về mapper | Diễn giải cần tránh trong BATCH |
| --- | --- |
| `int` / `Integer` | Coi là số hàng cuối cùng ngay tại mapper call |
| `long` / `Long` | Coi là generated ID hoặc số hàng đã được DB xác nhận |
| `boolean` / `Boolean` | Coi true/false là kết quả nghiệp vụ cuối cùng của statement |
| `void` | Coi không có exception tại call là chứng minh DB đã chấp nhận thao tác |

Một boolean có thể được tính từ giá trị đếm trả ngay theo quy tắc của MyBatis, chứ không phải từ kết quả `executeBatch` chưa xảy ra. Vì vậy, false không nhất thiết có nghĩa DB đã thực thi và tác động 0 hàng.

`void` có thể là chữ ký phù hợp để tránh khuyến khích caller đọc một số đếm chưa có, nhưng ứng dụng vẫn phải kiểm tra lỗi và kết quả ở ranh giới thực thi cần thiết.

## 4. Các phép kiểm tra quen thuộc có thể trở nên sai

| Kiểm tra ngay sau mapper call | Vì sao không dùng để kết luận batch thành công |
| --- | --- |
| `rows == 1` | Chưa có update count cuối cùng |
| `rows > 0` | Đang diễn giải giá trị nội bộ như số hàng |
| `rows != 0` | Giá trị không bằng 0 vẫn không chứng minh statement đã chạy |
| `rows < 0` | Không phải mọi giá trị âm ở thời điểm này là thất bại JDBC |
| `insertedId = mapper.insert(...)` | DML trả số đếm theo hợp đồng, không tự chuyển thành ID |
| Không có exception | Lỗi ràng buộc có thể chưa được phát hiện cho tới flush |

Các phép kiểm tra này có thể hoàn toàn hợp lệ với executor thực thi ngay theo hợp đồng phù hợp. Vấn đề là đổi sang BATCH nhưng giữ nguyên thời điểm diễn giải như cũ.

## 5. Hệ quả với UPDATE có điều kiện nghiệp vụ

Giả sử câu lệnh giữ tồn:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity}
```

Ứng dụng cần biết có đúng một hàng được giảm trước khi quyết định giữ hàng thành công.

Với BATCH, logic sau không thể giữ nguyên giả định:

```java
int rows = mapper.reserveStock(productId, quantity);
if (rows != 1) {
    throw new IllegalStateException("Stock was not reserved");
}
```

Một thao tác chưa thực thi không thể cung cấp thông tin “còn đủ tồn hay không” theo cách đó. Ngược lại, coi `rows != 0` là thành công có thể làm code tiếp tục dù chưa biết DB sẽ cập nhật được hàng nào.

Các hướng hợp lệ cần cân nhắc:

- Dùng SIMPLE hoặc REUSE khi cần kết quả ngay để phân nhánh.
- Thiết kế một ranh giới flush rồi kiểm tra kết quả trước bước tiếp theo.
- Đổi cách xử lý nghiệp vụ để không cần quyết định theo từng row count tức thời, nếu hợp đồng cho phép.

Không chọn cách thứ ba chỉ để giữ tốc độ mà bỏ invariant. Một batch nhanh nhưng công bố sai kết quả không đáp ứng yêu cầu truy cập dữ liệu.

## 6. Đọc BatchResult sau khi thực thi

API chủ động:

```java
List<BatchResult> results = session.flushStatements();
```

Mỗi `BatchResult` cung cấp thông tin về một nhóm statement đã được xử lý, trong đó có:

```java
result.getMappedStatement();
result.getSql();
result.getParameterObjects();
result.getUpdateCounts();
```

`BatchResult` thuộc `org.apache.ibatis.executor`; `List` thuộc `java.util`.

Một nhóm có thể chứa nhiều object tham số. Không mặc định một BatchResult bằng một mapper call hoặc một hàng. SQL động và thứ tự các loại statement có thể làm xuất hiện nhiều nhóm trong cùng một lần flush.

Khi cần báo kết quả theo từng dòng input, phải giữ được quan hệ giữa object tham số, nhóm thực thi và update counts. Nếu mapper có nhiều `@Param`, object tham số mà MyBatis giữ còn có thể là map wrapper thay vì DTO trực tiếp.

## 7. Update counts cần chính sách xử lý rõ ràng

JDBC có các kết quả sau:

| Giá trị | Cách hiểu |
| --- | --- |
| Số không âm | Số hàng driver báo cho thao tác tương ứng |
| `Statement.SUCCESS_NO_INFO` | Thực thi thành công nhưng không có số hàng cụ thể |
| `Statement.EXECUTE_FAILED` | Mã thất bại trong ngữ cảnh batch tương ứng |

`Statement` thuộc `java.sql`. Không cộng mọi phần tử như các số hàng thông thường, vì các mã âm là trạng thái, không phải số lượng âm.

### Hai hợp đồng khác nhau

Nếu nghiệp vụ chỉ cần biết các lệnh INSERT được thực thi thành công và chấp nhận số đếm không cụ thể, có thể có chính sách chấp nhận `SUCCESS_NO_INFO`.

Nếu nghiệp vụ bắt buộc xác nhận chính xác một hàng cho từng thao tác, `SUCCESS_NO_INFO` không chứng minh được điều đó. Có thể phải chọn driver/cấu hình có số đếm phù hợp, thêm cách xác minh đáng tin cậy hoặc dùng executor thực thi ngay theo hợp đồng cần thiết.

Ví dụ một helper cố ý nghiêm ngặt:

```java
private static void requireExactSingleRowCounts(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count != 1) {
                throw new IllegalStateException(
                        "Expected an exact update count of one, got " + count);
            }
        }
    }
}
```

Helper này sẽ từ chối cả `SUCCESS_NO_INFO`. Đây là lựa chọn hợp đồng, không phải bộ kiểm tra chung nên áp dụng mù cho mọi batch hoặc driver.

## 8. Ví dụ đặt kiểm tra tại ranh giới flush

Command có thể chứa ID nhận từ DB và dữ liệu đầu vào:

```java
public class NewAccount {
    private Long id;
    private final String email;

    public NewAccount(String email) {
        this.email = email;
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
}
```

Mapper dùng `void` để caller không đọc một số đếm tức thời:

```java
public interface AccountBatchMapper {
    @Insert("INSERT INTO app_account (email) VALUES (#{email})")
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    void insert(NewAccount account);
}
```

Các annotation thuộc `org.apache.ibatis.annotations`. Bảng được cấu hình sinh khóa và email có các ràng buộc phù hợp.

Luồng MyBatis thuần với transaction JDBC không auto-commit:

```java
try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        AccountBatchMapper mapper = session.getMapper(AccountBatchMapper.class);
        for (NewAccount account : accounts) {
            mapper.insert(account);
        }

        List<BatchResult> results = session.flushStatements();
        requireExactSingleRowCounts(results);

        session.commit();
    } catch (RuntimeException failure) {
        session.rollback();
        throw failure;
    }
}
```

Ví dụ chỉ dùng helper nghiêm ngặt khi driver và hợp đồng của ứng dụng thực sự hỗ trợ yêu cầu số đếm đó. Với dữ liệu lớn, cần thêm ranh giới flush để giới hạn hàng chờ; điều đó không nhất thiết đồng nghĩa commit từng lô.

Sau flush, các kết quả mới phản ánh thực thi JDBC. Trước commit, chúng vẫn không phải bằng chứng rằng thay đổi đã được lưu trong một transaction hoàn tất.

## 9. Generated key không phải một tín hiệu thành công tổng quát

Với JDBC generated keys, ID có thể chưa được gán cho object cho tới khi batch được thực thi. Không làm:

```java
mapper.insert(account);
Long id = account.getId();
// Không mặc định id đã sẵn sàng hoặc bản ghi đã tồn tại bền vững.
```

Nhưng chiều ngược lại cũng cần hiểu: có ID không luôn chứng minh INSERT đã chạy. Ứng dụng có thể cấp ID từ trước, hoặc một chiến lược như lấy khóa trước INSERT có thể đã xác định ID trước khi DML batch thực thi.

Ngay cả ID nhận được sau flush vẫn có thể thuộc một transaction sẽ rollback. Object Java thường giữ ID đó sau rollback.

Do đó, cần tách ba câu hỏi:

1. Giá trị định danh đã được cấp chưa?
2. Statement tạo bản ghi đã được thực thi chưa?
3. Transaction chứa statement đã commit chưa?

Không dùng một thuộc tính ID để trả lời thay cả ba.

## 10. Flush có thể xảy ra ngoài một lời gọi flush tường minh

Commit có thể thực thi phần batch còn chờ trước khi hoàn thành transaction. Một truy vấn được batch executor gửi tới JDBC cũng có thể làm flush trước khi đọc theo cơ chế xử lý của nó.

Vì vậy, lỗi có thể xuất hiện tại:

- `session.flushStatements()`.
- Một SELECT liên quan thực sự đi qua đường thực thi DB.
- `session.commit()`.
- Ranh giới transaction của framework khi nó hoàn thành công việc.

Không mặc định mọi SELECT đều là một điểm flush đáng tin cậy, vì cache hoặc đường xử lý khác có thể ảnh hưởng việc nó có thực thi JDBC hay không. Dùng API flush tường minh khi cần quan sát BatchResult.

Nếu để commit tự flush, `commit()` không trả danh sách update counts. Gọi `flushStatements()` sau khi commit rồi nhận danh sách rỗng không lấy lại được lịch sử kết quả đã được xử lý trước đó. Muốn kiểm tra kết quả, đặt điểm flush trước khi hoàn thành giao dịch.

## 11. Khi batch lỗi, kết quả có thể chỉ là từng phần

Driver có thể dừng ở thao tác lỗi hoặc có quy tắc tiếp tục thực thi những phần khác theo khả năng và cấu hình. Exception batch có thể chứa update counts của phần đã được xử lý.

MyBatis cũng có thể cung cấp thông tin về các nhóm đã thực thi trước nhóm lỗi. Những nhóm đó là “đã thực thi”, không phải “đã commit”.

Không suy ra:

```text
nhóm đầu có update count thành công
=> nhóm đầu đã được lưu và không thể rollback
```

Trong một transaction không auto-commit hợp lệ, các thay đổi đã flush trước đó vẫn thuộc phần có thể rollback cho tới khi commit.

Cũng không retry riêng những dòng mà caller đoán là thất bại chỉ từ một mảng kết quả không đầy đủ. Trước hết xác định trạng thái transaction, rollback toàn bộ đơn vị công việc nếu đó là hợp đồng, rồi áp dụng chính sách retry và idempotency phù hợp.

Nếu commit đã có kết quả chưa xác định do lỗi kết nối, cần đối chiếu dữ liệu hoặc khóa yêu cầu, không xem update counts trước đó là bằng chứng cuối cùng.

## 12. Tương quan kết quả với dòng đầu vào

Với import cần báo lỗi theo dòng, có thể giữ một định danh nguồn trong command, chẳng hạn `sourceRowNumber`, dù trường đó không được INSERT vào DB.

Khi đọc BatchResult:

- Xác định mapped statement hoặc nhóm thao tác đang kiểm tra.
- Đối chiếu danh sách parameter objects với update counts theo hợp đồng JDBC nhận được.
- Không mặc định mọi object là cùng kiểu nếu một flush chứa nhiều mapper method.
- Không tự gán kết quả thiếu cho các input còn lại như thể chúng đã thành công.
- Ghi nhận rõ kết quả đang ở mức thực thi hay đã qua commit.

Giữ vị trí input hữu ích hơn việc chỉ log một chỉ số trong nhóm batch, vì việc đổi thứ tự để tăng khả năng gom statement có thể làm chỉ số đó khác dòng dữ liệu gốc.

Không công bố “tất cả dòng thành công” ra ngoài trước ranh giới transaction nếu một lỗi sau đó còn có thể rollback toàn bộ lô.

## 13. Đường MyBatis-Spring có cùng giới hạn về thời điểm

Với template hoặc mapper được cấu hình BATCH, `@Transactional` không làm giá trị trả ngay thành update count thật. Nó điều phối transaction, không thay đổi việc statement có đang chờ batch hay không.

Có thể dùng một điểm flush được hỗ trợ, chẳng hạn phương thức mapper:

```java
@Flush
List<BatchResult> flush();
```

`@Flush` thuộc `org.apache.ibatis.annotations`. Caller vẫn phải diễn giải BatchResult và để transaction manager hoàn thành commit/rollback; không gọi commit thủ công trên SqlSessionTemplate.

Một service method có thể chạy hết vòng lặp mà chưa gặp lỗi DB, rồi lỗi xuất hiện khi transaction kết thúc qua hạ tầng Spring. Thiết kế báo kết quả và xử lý exception phải tính tới điểm đó.

Nếu một bước cần row count ngay để quyết định nghiệp vụ, cân nhắc executor khác hoặc một điểm thực thi rõ, thay vì coi Spring sẽ tự giải quyết sự khác biệt thời gian này.

## 14. Kiểm thử mà không vô tình thay đổi thời điểm flush

Một lỗi trong kiểm thử là xếp INSERT rồi gọi SELECT để “xem DB đã nhận chưa”. SELECT đó có thể chính là thao tác làm batch được flush, nên phép đo đã thay đổi trạng thái cần quan sát.

Để kiểm tra hàng chờ, có thể dùng instrumentation ở JDBC để quan sát lời gọi thực thi batch. Để kiểm tra dữ liệu sau flush hoặc commit, dùng phạm vi query và isolation phù hợp, đồng thời nói rõ điểm thực thi đã diễn ra.

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| Mapper call trước flush | Không dùng giá trị trả ngay làm số hàng cuối cùng |
| Mapper trả boolean | Không coi boolean là kết quả DB cuối cùng trong batch |
| Lỗi unique constraint | Có thể chưa xuất hiện ở mapper call, nhưng được xử lý tại điểm thực thi |
| Flush thành công rồi rollback | Hàng không được giữ lại sau transaction theo hợp đồng |
| Generated key | Thời điểm gán và trạng thái object sau rollback được hiểu đúng |
| SUCCESS_NO_INFO | Chính sách chấp nhận hoặc từ chối được kiểm tra rõ |
| Nhiều nhóm BatchResult | Tương quan input không bị lẫn giữa các nhóm |
| Commit tự flush | Đường lỗi tại commit không bị bỏ sót |

Một connection khác không nhìn thấy dữ liệu chưa commit chưa chứng minh statement vẫn chưa thực thi: nó có thể đã flush nhưng đang được isolation che khỏi bên ngoài. Cần phân biệt quan sát thực thi JDBC với quan sát dữ liệu đã commit.

## 15. Quy tắc chọn hợp đồng phương thức

| Nhu cầu của caller | Cách tổ chức nên cân nhắc |
| --- | --- |
| Quyết định theo số hàng ngay | SIMPLE/REUSE với hợp đồng DML phù hợp |
| Ghi nhiều dòng, không cần kết quả từng call | Mapper có chữ ký không gây hiểu nhầm, kiểm tra ở flush |
| Bắt buộc số hàng chính xác từng dòng | Kiểm chứng driver và chính sách counts, không tự đổi SUCCESS_NO_INFO thành 1 |
| Cần generated key trước bước tiếp theo | Thiết kế pha thực thi hoặc chọn executor cung cấp thời điểm thích hợp |
| Báo trạng thái import cuối cùng | Chỉ công bố theo ranh giới commit đã thiết kế |

## 16. Những điểm cần nhớ

Trong BATCH, giá trị trả ngay từ mapper mô tả bước xếp thao tác theo implementation, không phải kết quả cuối cùng từ DB. Đổi sang boolean, long hoặc void không làm thời điểm thực thi thay đổi.

Đọc BatchResult sau khi thực thi, xử lý các mã JDBC đúng nghĩa và tách thành công statement khỏi thành công commit. Khi nghiệp vụ cần row count ngay, chọn executor hoặc ranh giới flush phù hợp thay vì giữ các phép kiểm tra của SIMPLE trên một batch chưa chạy.