# Deadlock, timeout khóa và thứ tự truy cập dữ liệu

Deadlock và timeout khóa xảy ra khi các giao dịch cạnh tranh tài nguyên trong cơ sở dữ liệu. MyBatis thực thi SQL và truyền lỗi về ứng dụng; nó không tự chọn lại thứ tự khóa hoặc tự chạy lại toàn bộ nghiệp vụ khi có xung đột.

Muốn xử lý đúng, cần phân biệt một giao dịch đang chờ với một chu trình deadlock, xác định phạm vi rollback và tổ chức mọi đường truy cập theo thứ tự tài nguyên nhất quán. Timeout và retry là các phần hỗ trợ, không thay thế thiết kế giao dịch.

## 1. Chờ khóa chưa phải deadlock

Giả sử A đang cập nhật một hàng còn B cũng muốn cập nhật hàng đó:

```text
A giữ khóa hàng 10
B muốn khóa hàng 10 --> chờ A hoàn tất
A commit
B tiếp tục
```

Đây có thể là hành vi cạnh tranh bình thường. B chỉ cần A giải phóng tài nguyên; chưa có chu trình phụ thuộc.

Deadlock xuất hiện khi các giao dịch chờ lẫn nhau theo một chu trình:

| Thời điểm | Giao dịch A | Giao dịch B |
|---|---|---|
| 1 | Giữ khóa tài khoản 10 | |
| 2 | | Giữ khóa tài khoản 20 |
| 3 | Muốn khóa 20, phải chờ B | |
| 4 | | Muốn khóa 10, phải chờ A |

```text
A giữ 10, chờ 20
    ^          |
    |          v
B chờ 10, giữ 20
```

Không giao dịch nào tự tiếp tục được nếu cả hai cùng giữ tài nguyên và chỉ chờ giao dịch còn lại. Cơ sở dữ liệu thường có cơ chế phát hiện, chọn một giao dịch làm nạn nhân và trả lỗi để phá chu trình.

Không nên thiết kế ứng dụng theo giả định một request cụ thể luôn là nạn nhân hoặc deadlock chỉ xảy ra khi hai câu SQL giống hệt nhau.

## 2. Phân biệt các loại timeout

| Hiện tượng | Đang chờ điều gì? | Cấu hình thường liên quan |
|---|---|---|
| Lock wait timeout | Một khóa hoặc tài nguyên khóa trong cơ sở dữ liệu | Thiết lập khóa của hệ quản trị/giao dịch |
| Query/statement timeout | Statement chạy quá thời gian cho phép | JDBC query timeout, MyBatis statement timeout, thiết lập statement của DB |
| Transaction timeout | Thời gian cho một đơn vị giao dịch | Hạ tầng transaction manager và cơ sở dữ liệu |
| Pool connection timeout | Chưa lấy được kết nối từ pool | Cấu hình pool như thời gian chờ kết nối |
| Timeout ở API hoặc nơi gọi | Chưa nhận được kết quả của toàn lời gọi | HTTP client/server hoặc hạ tầng điều phối |

Các loại này có thể liên quan nhưng không đồng nghĩa. Một query timeout có thể xảy ra vì statement chờ khóa quá lâu, nhưng nó cũng có thể xảy ra do quét hoặc sắp xếp dữ liệu tốn thời gian.

Pool timeout có thể xuất hiện vì nhiều giao dịch giữ kết nối trong lúc chờ khóa. Tuy nhiên, chỉ tăng thời gian chờ pool không giải quyết được chu trình deadlock phía cơ sở dữ liệu.

## 3. Thứ tự truy cập đối nghịch tạo điều kiện cho deadlock

Ví dụ chuyển dữ liệu giữa hai đối tượng:

```text
Luồng A: cập nhật đối tượng nguồn 10 rồi đối tượng đích 20
Luồng B: cập nhật đối tượng nguồn 20 rồi đối tượng đích 10
```

Cả hai đều theo quy tắc “nguồn trước, đích sau”, nhưng thứ tự khóa vật lý lại ngược nhau. Tên vai trò nghiệp vụ không phải một thứ tự tài nguyên thống nhất.

Một quy tắc dễ kiểm tra hơn là luôn tiếp cận các ID theo thứ tự tăng, bất kể chúng là nguồn hay đích:

```text
Mọi luồng: khóa ID nhỏ trước, ID lớn sau
```

Với nhiều bảng, còn cần một thứ tự nhóm tài nguyên phù hợp, chẳng hạn luôn thao tác bảng đơn hàng trước bảng tồn kho trong mọi đường liên quan. Không chỉ sửa một service rồi để luồng hủy đơn, tác vụ nền hoặc migration tiếp tục lấy khóa ngược lại.

Thứ tự thống nhất giúp giảm một nhóm deadlock, nhưng không chứng minh mọi deadlock đã biến mất. Khóa liên quan đến index, khóa ngoại, trigger hoặc các statement khác vẫn có thể tham gia.

## 4. Ví dụ khóa hàng theo thứ tự trong MyBatis

Ví dụ dùng cú pháp `FOR UPDATE` phù hợp với PostgreSQL/MySQL trong những cấu hình tương ứng:

```java
public interface AccountMapper {
    Long lockById(@Param("id") long id);

    int debit(@Param("id") long id,
              @Param("amount") BigDecimal amount);

    int credit(@Param("id") long id,
               @Param("amount") BigDecimal amount);
}
```

```xml
<mapper namespace="example.account.AccountMapper">

    <select id="lockById"
            resultType="long"
            useCache="false"
            flushCache="true">
        SELECT id
        FROM account
        WHERE id = #{id}
        FOR UPDATE
    </select>

    <update id="debit">
        UPDATE account
        SET balance = balance - #{amount}
        WHERE id = #{id}
          AND balance &gt;= #{amount}
    </update>

    <update id="credit">
        UPDATE account
        SET balance = balance + #{amount}
        WHERE id = #{id}
    </update>

</mapper>
```

Interface cần nằm trong package khớp namespace; `@Param` thuộc MyBatis và `BigDecimal` thuộc `java.math`. Các XML được khai báo đầy đủ theo định dạng của dự án.

Đối với statement có mục đích lấy khóa, không muốn lần đọc được phục vụ bằng một kết quả cache cũ. Ví dụ tắt cache cấp hai và yêu cầu flush khi gọi SELECT ngoài cùng để tránh tái sử dụng local cache trước đó theo đường thông thường.

Đây không phải một setting thay thế cho giao dịch. `FOR UPDATE` cần nằm trong giao dịch có vòng đời phù hợp; nếu khóa được giải phóng ngay sau một statement auto-commit, nó không bảo vệ được cả chuỗi thao tác phía sau như dự kiến.

## 5. Service khóa tài nguyên trước rồi thực hiện nghiệp vụ

```java
@Service
public class TransferService {
    private final AccountMapper accountMapper;

    public TransferService(AccountMapper accountMapper) {
        this.accountMapper = accountMapper;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId) {
            throw new IllegalArgumentException("Hai tài khoản phải khác nhau");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Số tiền phải lớn hơn 0");
        }

        long firstId = Math.min(fromId, toId);
        long secondId = Math.max(fromId, toId);

        if (accountMapper.lockById(firstId) == null
                || accountMapper.lockById(secondId) == null) {
            throw new IllegalStateException("Không tìm thấy tài khoản");
        }

        if (accountMapper.debit(fromId, amount) != 1) {
            throw new IllegalStateException("Không đủ điều kiện trừ tiền");
        }
        if (accountMapper.credit(toId, amount) != 1) {
            throw new IllegalStateException("Không cộng được tiền");
        }
    }
}
```

Giả định lời gọi đi qua proxy Spring, manager dùng đúng nguồn dữ liệu và các phương thức ghi dùng Executor cho kết quả số hàng tức thời phù hợp.

Hai giao dịch chuyển ngược chiều đều thử khóa ID nhỏ trước. Một giao dịch có thể chờ ngay ở khóa đầu thay vì giữ hai đầu đối nghịch rồi tạo chu trình như ví dụ ban đầu.

Ví dụ minh họa thứ tự khóa, không phải toàn bộ thiết kế của một hệ thống giao dịch nghiệp vụ. Các đường khác đụng tới cùng dữ liệu cũng phải tuân theo quy tắc tài nguyên đã chọn.

Không chỉ thêm `ORDER BY id` vào một câu UPDATE bất kỳ rồi coi thứ tự lấy mọi khóa bên trong đã được bảo đảm. Kế hoạch thực thi và cách khóa phụ thuộc hệ quản trị; chọn kỹ thuật mà hệ thống có thể kiểm chứng.

## 6. Giữ giao dịch ngắn và phạm vi khóa hẹp

Thứ tự nhất quán hiệu quả hơn khi giao dịch không giữ khóa lâu hơn cần thiết.

Những nguyên nhân thường kéo dài thời gian giữ khóa gồm:

- Gọi một dịch vụ mạng chậm sau khi đã ghi dữ liệu.
- Chờ người dùng hoặc tác vụ khác trong lúc giao dịch còn mở.
- Truy vấn thiếu index làm đọc nhiều hàng trước khi xác định đối tượng cần ghi.
- Một batch lớn giữ nhiều khóa cho đến cuối giao dịch.
- Nhiều bước đọc/ghi không cần thiết bị đưa chung vào một ranh giới transaction.

Có thể chuẩn bị dữ liệu đầu vào và thực hiện những tính toán thuần Java trước lúc lấy khóa. Tuy nhiên, các điều kiện có thể thay đổi do cạnh tranh vẫn cần được kiểm tra lại bằng SQL hoặc cơ chế giao dịch phù hợp.

Chia nhỏ giao dịch làm giảm thời gian giữ khóa nhưng thay đổi tính nguyên tử của toàn luồng. Không tách chỉ để giảm deadlock nếu nghiệp vụ yêu cầu các thay đổi phải hoàn tất cùng nhau mà chưa có cơ chế phối hợp thay thế.

## 7. Cấu hình timeout trong MyBatis

Một statement có thể đặt query timeout:

```xml
<update id="updateStatus" timeout="5">
    UPDATE purchase_order
    SET status = #{status}
    WHERE id = #{id}
</update>
```

MyBatis cũng có thiết lập mặc định:

```yaml
mybatis:
  configuration:
    default-statement-timeout: 5
```

Giá trị statement timeout được dùng theo hợp đồng JDBC, tính bằng giây trong cấu hình này. Khả năng hủy lệnh và thời điểm lỗi trả về vẫn phụ thuộc driver cùng cơ sở dữ liệu.

Đây không phải cấu hình trực tiếp một lock timeout riêng cho mọi hệ quản trị. Ví dụ PostgreSQL có thể đặt giới hạn chờ khóa trong giao dịch bằng một lệnh riêng:

```sql
SET LOCAL lock_timeout = '2s';
```

Lệnh trên có phạm vi và cú pháp riêng của PostgreSQL, cần chạy trong giao dịch phù hợp trước statement cần chịu chính sách đó. Không đem nó dùng chung cho MySQL hoặc SQL Server.

Transaction timeout của Spring cũng cần được hiểu theo cách hạ tầng áp dụng. Nó không phải một bộ đếm tự ngắt mọi dòng Java hoặc mọi lời gọi mạng tại đúng thời điểm tuyệt đối.

## 8. Sau lỗi, phải biết giao dịch còn ở trạng thái nào

Hệ quản trị có thể rollback toàn bộ giao dịch, chỉ hủy statement hoặc yêu cầu giao dịch phải được rollback trước khi tiếp tục. Deadlock và lock timeout cũng không nhất thiết có cùng hành vi.

Ví dụ, một môi trường có thể hủy cả giao dịch khi chọn nạn nhân deadlock, còn lock timeout theo cấu hình khác chỉ hủy statement. Không áp dụng một giả định duy nhất cho mọi database/driver.

Trong một service Spring, cách dễ điều phối thường là để lỗi phù hợp truyền qua ranh giới `@Transactional`, làm đơn vị công việc thất bại và hoàn tất rollback theo chính sách trước khi cân nhắc chạy lại.

Không bắt lỗi rồi tiếp tục chạy các câu ghi còn lại như thể những bước trước luôn còn nguyên hoặc luôn đã được hoàn tác. Cần hiểu trạng thái thực tế và hợp đồng nghiệp vụ của toàn giao dịch.

## 9. Retry ở ranh giới giao dịch mới

Deadlock có thể là một tình huống tạm thời mà lần thử mới với thứ tự thời gian khác sẽ thành công. Nhưng retry phải chạy lại đơn vị công việc đúng nghĩa, sau khi lần thất bại đã được kết thúc.

```text
Bộ điều phối retry
    +-- lần 1 --> giao dịch 1 --> deadlock --> rollback xong
    +-- chờ theo chính sách
    +-- lần 2 --> giao dịch 2 --> đọc/kiểm tra lại --> ghi --> commit
```

Không chỉ lặp lại câu SQL cuối trong cùng giao dịch đã gặp lỗi. Các dữ liệu đã đọc, những khóa đã lấy và những ghi trước đó có thể không còn ở trạng thái mà lần thử mới cần.

Một cách tổ chức trong Spring là để bộ điều phối retry gọi một phương thức giao dịch của bean khác qua proxy. Bộ điều phối không bao toàn bộ vòng retry trong cùng một giao dịch dài; mỗi lần gọi cần có ranh giới thật sự phù hợp.

Nếu đã có giao dịch bao ngoài, cần đánh giá lại propagation và ý nghĩa hoàn tất. `REQUIRES_NEW` tạo giao dịch riêng nhưng cũng tạo khả năng phần trong commit độc lập với phần ngoài; không dùng nó như mẹo bỏ qua việc thiết kế đơn vị công việc.

Chính sách retry nên gồm:

- Chỉ nhận diện những lỗi mà dự án đã xác định có thể thử lại.
- Giới hạn số lần thử và tổng thời gian chờ.
- Có backoff, thường kèm biến thiên thời gian để tránh các tác vụ đồng loạt tranh lại.
- Đọc và kiểm tra lại dữ liệu cần thiết trong lần giao dịch mới.
- Bảo đảm các tác động bên ngoài có thể lặp an toàn hoặc được phối hợp đúng cách.

Một thông báo “deadlock” không làm việc gửi email hoặc gọi hệ thống ngoài trước lỗi tự được hoàn tác. Thiết kế tác động đó cùng cơ chế giao dịch, chẳng hạn một quy trình outbox khi phù hợp.

## 10. Nhận diện lỗi bằng thông tin có cấu trúc

MyBatis-Spring có thể dịch lỗi JDBC sang các nhóm `DataAccessException`. Tùy driver và phiên bản thư viện, lỗi khóa hoặc deadlock có thể nằm trong nhóm liên quan đến locking/concurrency hoặc một loại tổng quát hơn.

Không retry mọi `DataAccessException`. Một lỗi unique, SQL sai hoặc thiếu bảng thường không được giải quyết bằng việc chạy lại y nguyên.

Ưu tiên phân loại theo loại exception cùng mã lỗi/SQLState được kiểm chứng cho database đang dùng, giữ nguyên nguyên nhân gốc và cô lập logic phân loại ở một nơi. Không rải điều kiện `message.contains("deadlock")` khắp service.

Lock timeout còn có thể là dấu hiệu một giao dịch khác đang giữ khóa quá lâu. Retry liên tục có thể làm tăng tải nếu nguyên nhân giữ khóa không được xử lý.

## 11. Thu thập bằng chứng để tìm chu trình

Một báo cáo lỗi ở ứng dụng thường chỉ cho thấy giao dịch bị chọn làm nạn nhân, không tự mô tả đủ giao dịch còn lại.

Khi điều tra, cần liên kết được:

| Thông tin | Lý do cần |
|---|---|
| Statement và tham số khóa liên quan | Biết hàng hoặc miền dữ liệu bị cạnh tranh |
| Thứ tự các câu SQL trong từng giao dịch | Phát hiện thứ tự lấy tài nguyên đối nghịch |
| Thời điểm bắt đầu/kết thúc và thời gian chờ | Phân biệt giao dịch dài với truy vấn tự chạy chậm |
| Kết nối, phiên DB hoặc định danh giao dịch phù hợp | Liên kết log ứng dụng với chẩn đoán DB |
| Báo cáo deadlock/lock wait của hệ quản trị | Thấy khóa đang giữ, khóa đang chờ và các bên tham gia |
| Execution plan cùng index | Hiểu vì sao statement chạm tới nhiều hàng hoặc index hơn dự kiến |

Đọc cả các đường truy cập khác như tác vụ nền, trigger và những ứng dụng cùng dùng bảng. Không chỉ sửa câu SQL xuất hiện cuối stack trace mà bỏ qua giao dịch đang giữ khóa phía đối diện.

## 12. Kiểm thử cạnh tranh có kiểm soát

Để tái hiện thứ tự đối nghịch, dùng hai kết nối/giao dịch độc lập và điều phối các bước bằng latch hoặc barrier trước những vị trí thích hợp. Không dùng chung một `SqlSession` cho hai luồng.

Một kịch bản thử có thể là:

1. A khóa hàng 10, B khóa hàng 20.
2. Sau khi xác nhận cả hai đã giữ khóa đầu, A yêu cầu 20 và B yêu cầu 10.
3. Thu thập lỗi và xác nhận các giao dịch được kết thúc đúng cách.
4. Đổi cả hai đường sang cùng thứ tự 10 rồi 20.
5. Xác nhận kịch bản chu trình cũ không còn xuất hiện theo cấu trúc thử và dữ liệu cuối đúng.

Phép thử cần có thời hạn và luôn dọn tài nguyên khi thất bại. Một test chờ vô hạn có thể che lỗi điều phối của chính test thay vì cung cấp bằng chứng về ứng dụng.

Ngoài deadlock, kiểm tra riêng tình huống một giao dịch giữ khóa lâu còn giao dịch khác hết lock timeout. Đừng coi hai tình huống là cùng một bài thử.

Mock Mapper ném một exception khóa hữu ích để kiểm tra logic retry, nhưng không chứng minh thứ tự khóa hoặc rollback thật của cơ sở dữ liệu.

## 13. Quy tắc thiết kế

Chọn một thứ tự tài nguyên thống nhất, giữ giao dịch ngắn trong phạm vi nghiệp vụ cho phép và dùng SQL/index để thu hẹp công việc khóa. Phân biệt timeout ở từng tầng để cấu hình đúng mục tiêu.

Khi lỗi xảy ra, kết thúc giao dịch đúng cách rồi chỉ retry những tình huống đã được phân loại với giới hạn rõ ràng. MyBatis giúp giữ SQL và kết quả thực thi tường minh; tính đúng đắn khi có deadlock vẫn phụ thuộc thiết kế truy cập cùng ranh giới giao dịch của toàn ứng dụng.
