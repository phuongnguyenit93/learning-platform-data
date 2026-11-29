# Gọi stored procedure bằng statementType CALLABLE

MyBatis có thể gọi stored procedure thông qua JDBC `CallableStatement`. Trong mapper XML, khai báo `statementType="CALLABLE"`, dùng cú pháp gọi phù hợp với JDBC/driver và mô tả rõ các tham số `IN`, `OUT`, `INOUT`.

Khác với một câu truy vấn chỉ trả danh sách, procedure có thể đồng thời thay đổi dữ liệu, điền output vào đối tượng tham số và trả một hoặc nhiều result set. Vì vậy, cần xác định hợp đồng kết quả, ranh giới giao dịch và khác biệt của hệ quản trị trước khi viết mapper.

## 1. CALLABLE thay đổi loại statement, không tự suy ra hợp đồng

MyBatis hỗ trợ các loại statement như `PREPARED`, `STATEMENT` và `CALLABLE`. Với `CALLABLE`, hạ tầng sử dụng JDBC API tương ứng để đăng ký output và thực thi lời gọi.

```text
Mapper method
      |
      v
Mapped statement có statementType=CALLABLE
      |
      v
CallableStatement
      |
      +-- bind IN
      +-- đăng ký OUT/INOUT
      +-- thực thi procedure/function phù hợp
      +-- đọc result set và output
```

`CALLABLE` không tự làm các việc sau:

- Tạo procedure trong cơ sở dữ liệu.
- Phát hiện mọi tham số theo tên của procedure.
- Chuyển output thành return value Java bất kỳ.
- Chứng nhận một cú pháp gọi chạy giống nhau ở mọi vendor.
- Tự xử lý mọi mã kết quả nghiệp vụ như ngoại lệ.

Ứng dụng vẫn phải khai báo đúng thứ tự, mode và JDBC type.

## 2. Phân biệt các kênh kết quả

| Kênh | Ví dụ | Cách suy nghĩ |
|---|---|---|
| Tham số OUT | `remaining_quantity` | Giá trị được điền vào thuộc tính của đối tượng tham số |
| Tham số INOUT | Số thứ tự nhận vào rồi cập nhật | Vừa đọc giá trị đầu vào vừa nhận giá trị sau thực thi |
| Result set | Danh sách đơn hàng | Cần result mapping như các truy vấn khác |
| Update count JDBC | Số hàng mà driver báo cho thao tác | Không mặc định là mã thành công nghiệp vụ |
| Return value/status của routine | Giá trị function hoặc status theo vendor | Cần cú pháp/đăng ký tham số trả về phù hợp |

Một procedure trả mã `0` qua OUT không có nghĩa phương thức mapper nên trả `int` rồi tự nhận được số 0 đó. Return value của mapped method và thuộc tính OUT là hai đường khác nhau.

## 3. Các mode tham số

| Mode | Ý nghĩa | Yêu cầu chính |
|---|---|---|
| `IN` | Truyền dữ liệu vào procedure | Có giá trị hoặc null được bind đúng JDBC type |
| `OUT` | Nhận dữ liệu từ procedure | Có JDBC type và thuộc tính nhận output phù hợp |
| `INOUT` | Truyền vào và nhận lại | Có cả khả năng đọc giá trị đầu vào và ghi giá trị output |

Ví dụ một binding:

```text
#{resultCode, mode=OUT, jdbcType=INTEGER, javaType=java.lang.Integer}
```

`resultCode` là đường dẫn property trong đối tượng tham số MyBatis, không phải cú pháp gọi tên biến cục bộ của procedure.

Với OUT/INOUT, khai báo `jdbcType` rõ ràng là bắt buộc theo cơ chế đăng ký output của MyBatis. `javaType` có thể hữu ích hoặc cần thiết khi kiểu suy luận không đủ rõ, đặc biệt với map hoặc kiểu tùy biến.

Dùng wrapper như `Integer`, `Long` cho output có thể null. Một kiểu nguyên thủy không thể biểu đạt SQL null hoặc trạng thái “output chưa được điền” một cách rõ ràng.

## 4. Ví dụ cụ thể trên SQL Server

Để tránh giả định mọi vendor có cùng DDL/cách gọi, ví dụ chính dùng SQL Server. Procedure nhận SKU và lượng muốn giữ, rồi trả:

- `result_code = 0`: đã giảm lượng khả dụng.
- `result_code = 10`: không áp dụng, do SKU không tồn tại hoặc không đủ lượng.
- `remaining`: lượng còn lại khi thành công; null khi không áp dụng.

Bảng:

```sql
CREATE TABLE dbo.inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity BIGINT NOT NULL,
    CHECK (available_quantity >= 0)
);
```

Procedure, được tạo bằng batch/migration phù hợp:

```sql
CREATE PROCEDURE dbo.reserve_stock
    @sku_id BIGINT,
    @quantity BIGINT,
    @result_code INT OUTPUT,
    @remaining BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    IF @quantity <= 0
    BEGIN
        THROW 50001, 'quantity must be positive', 1;
    END;

    SET @result_code = 10;
    SET @remaining = NULL;

    DECLARE @changed INT;

    UPDATE dbo.inventory
    SET available_quantity = available_quantity - @quantity
    WHERE sku_id = @sku_id
      AND available_quantity >= @quantity;

    SET @changed = @@ROWCOUNT;

    IF @changed = 1
    BEGIN
        SET @result_code = 0;
        SELECT @remaining = available_quantity
        FROM dbo.inventory
        WHERE sku_id = @sku_id;
    END;
END;
```

Ví dụ không tự commit bên trong procedure; caller quản lý giao dịch. Khi caller giữ một giao dịch phù hợp, cập nhật và việc đọc giá trị sau cập nhật nằm trong phạm vi đó.

`SET NOCOUNT ON` giảm các thông báo update count trung gian của SQL Server, nhưng không thay thế OUT `result_code` và không làm `@@ROWCOUNT` mất ý nghĩa như trong procedure này.

## 5. Đối tượng tham số mutable để nhận OUT

```java
package example.inventory;

public class ReserveStockCall {
    private long skuId;
    private long quantity;
    private Integer resultCode;
    private Long remaining;

    public long getSkuId() {
        return skuId;
    }

    public void setSkuId(long skuId) {
        this.skuId = skuId;
    }

    public long getQuantity() {
        return quantity;
    }

    public void setQuantity(long quantity) {
        this.quantity = quantity;
    }

    public Integer getResultCode() {
        return resultCode;
    }

    public void setResultCode(Integer resultCode) {
        this.resultCode = resultCode;
    }

    public Long getRemaining() {
        return remaining;
    }

    public void setRemaining(Long remaining) {
        this.remaining = remaining;
    }
}
```

Đối tượng có setter cho output để MyBatis điền giá trị sau lời gọi. Không dùng một record bất biến rồi kỳ vọng MyBatis có thể sửa các thành phần OUT như JavaBean mutable này.

Mỗi lần gọi nên có đối tượng tham số riêng. Không đặt một instance `ReserveStockCall` dùng chung cho nhiều request hoặc thread vì các output sẽ bị ghi đè lẫn nhau.

## 6. Mapper XML gọi procedure

Interface:

```java
package example.inventory;

public interface StockProcedureMapper {
    void reserveStock(ReserveStockCall call);
}
```

XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.StockProcedureMapper">
    <update id="reserveStock"
            parameterType="example.inventory.ReserveStockCall"
            statementType="CALLABLE">
        {call dbo.reserve_stock(
            #{skuId, mode=IN, jdbcType=BIGINT},
            #{quantity, mode=IN, jdbcType=BIGINT},
            #{resultCode, mode=OUT, jdbcType=INTEGER, javaType=java.lang.Integer},
            #{remaining, mode=OUT, jdbcType=BIGINT, javaType=java.lang.Long}
        )}
    </update>
</mapper>
```

Các placeholder được gắn vào vị trí theo thứ tự trong lời gọi. Tên property Java không tự đổi thứ tự tham số procedure. Nếu đảo hai output cùng kiểu, câu SQL có thể chạy nhưng ứng dụng đọc sai ý nghĩa.

Mapper dùng một bean tham số trực tiếp nên XML truy cập `skuId`, `quantity`, `resultCode`, `remaining`. Nếu thêm `@Param("call")` cho tham số interface, đường dẫn cần tương ứng như `call.skuId`, không giữ nguyên XML rồi kỳ vọng wrapper tên không ảnh hưởng.

Phương thức trả `void` để hợp đồng output rõ ràng: sau lời gọi, đọc các thuộc tính được điền trong `call`. Không dựa vào update count của procedure làm mã kết quả nghiệp vụ.

## 7. Service xử lý output trong giao dịch Spring

```java
package example.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockProcedureService {
    private final StockProcedureMapper stockProcedureMapper;

    public StockProcedureService(StockProcedureMapper stockProcedureMapper) {
        this.stockProcedureMapper = stockProcedureMapper;
    }

    @Transactional
    public long reserve(long skuId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }

        ReserveStockCall call = new ReserveStockCall();
        call.setSkuId(skuId);
        call.setQuantity(quantity);

        stockProcedureMapper.reserveStock(call);

        if (call.getResultCode() == null) {
            throw new IllegalStateException("Procedure không trả resultCode");
        }
        if (call.getResultCode() != 0) {
            throw new IllegalStateException("Không thể giữ đủ lượng yêu cầu");
        }
        if (call.getRemaining() == null) {
            throw new IllegalStateException("Procedure không trả lượng còn lại");
        }

        return call.getRemaining();
    }
}
```

Service phải được gọi qua hạ tầng giao dịch Spring phù hợp, với mapper và transaction manager dùng đúng datasource. Output thành công chưa tự chứng minh giao dịch ngoài cùng đã commit; một bước sau vẫn có thể làm rollback.

Procedure trả mã thất bại không tự làm Spring rollback. Trong ví dụ, service chuyển kết quả không thành công thành runtime exception. Với procedure khác, mã thất bại có thể xuất hiện sau các thay đổi tạm; code phải hiểu contract để kết thúc giao dịch đúng.

Ngược lại, lỗi SQL do procedure ném ra có thể được driver và MyBatis-Spring chuyển thành ngoại lệ truy cập dữ liệu phù hợp. Không bắt rồi bỏ qua chỉ để tiếp tục dùng một giao dịch có thể đã lỗi.

## 8. INOUT cần có cả giá trị vào và nơi nhận giá trị ra

Ví dụ binding cho một giá trị được procedure điều chỉnh:

```text
#{adjustedQuantity, mode=INOUT, jdbcType=BIGINT, javaType=java.lang.Long}
```

Trước lời gọi:

```java
call.setAdjustedQuantity(12L);
```

Sau lời gọi, getter có thể trả giá trị đã điều chỉnh theo contract của routine.

Đây là ví dụ một property INOUT cho một bean/procedure có khai báo tương ứng, không phải thuộc tính tự có của `ReserveStockCall` ở trên. Muốn áp dụng, cần thêm property và thay đổi signature procedure/lời gọi phù hợp.

Không khai báo `OUT` cho tham số mà procedure cần đọc giá trị ban đầu. Cũng không khai báo `IN` rồi kỳ vọng MyBatis tự ghi lại giá trị mà procedure đã thay đổi.

## 9. Procedure trả result set

Với procedure chỉ đọc và trả một result set, có thể dùng `<select>`:

```xml
<select id="findRecentOrders"
        statementType="CALLABLE"
        resultMap="orderRowResult"
        useCache="false">
    {call dbo.find_recent_orders(
        #{customerId, mode=IN, jdbcType=BIGINT}
    )}
</select>
```

Interface tương ứng có thể trả `List<OrderRow>`, còn `orderRowResult` ánh xạ những cột thực tế procedure trả. Tên class/result map ở đoạn này là minh họa cho routine riêng, cần được định nghĩa trong ứng dụng.

Nếu procedure vừa thay đổi dữ liệu vừa trả result set, không chỉ khai báo như một truy vấn đọc rồi bỏ qua tác động ghi. Với MyBatis có hỗ trợ `affectData`, có thể dùng cấu hình thích hợp:

```xml
<select id="changeAndReturnOrders"
        statementType="CALLABLE"
        resultMap="orderRowResult"
        affectData="true"
        flushCache="true"
        useCache="false">
    {call dbo.change_and_return_orders(
        #{batchId, mode=IN, jdbcType=BIGINT}
    )}
</select>
```

Cần xác minh hỗ trợ ở phiên bản đang dùng, cách procedure trả kết quả và quản lý giao dịch. `<update>` output-only trong ví dụ chính không cần chuyển sang `<select>` chỉ để nhận OUT.

## 10. Nhiều result set và REF CURSOR

Một procedure có thể trả nhiều result set hoặc trả cursor qua OUT theo cơ chế vendor.

Với nhiều result set, cần khai báo các result map, tên result set và quan hệ tương ứng nếu muốn dựng đồ thị đối tượng. Thuộc tính `resultSets` và mapping association/collection liên quan không tự suy ra contract từ thứ tự các bảng được SELECT trong procedure.

Cần kiểm tra:

- Các result set xuất hiện theo thứ tự nào.
- Có update count trung gian không.
- Những result set nào liên kết theo khóa nào.
- Output có sẵn ở thời điểm nào theo cơ chế của driver.

Với Oracle REF CURSOR, một binding OUT có thể cần `jdbcType=CURSOR` và `resultMap` tương ứng, chẳng hạn:

```text
#{orders, mode=OUT, jdbcType=CURSOR, resultMap=orderRowResult}
```

Đây không phải một output scalar như `Long`. Kiểu dữ liệu thuộc tính nhận, result map và chữ ký procedure phải phù hợp với hỗ trợ của MyBatis/Oracle driver.

Không xem REF CURSOR, nhiều result set JDBC và `Cursor<T>` Java như ba tên gọi thay thế cho cùng một contract. Chúng có cách khai báo và vòng đời khác nhau.

## 11. Return value không giống OUT thông thường

JDBC còn có dạng escape trả về một giá trị:

```text
{? = call routine_name(...)}
```

Trong MyBatis, dấu hỏi trả về có thể được biểu đạt bằng một placeholder OUT tương ứng. Tuy nhiên, ý nghĩa của giá trị đó phụ thuộc routine là function hay procedure/status theo vendor và khả năng driver.

Không đổi mọi procedure thành dạng `? = call` để cố lấy mã thành công. Nếu contract hiện tại dùng một tham số OUT, hãy giữ tham số OUT đúng vị trí.

Nếu routine thực hiện insert và trả khóa mới, nên mô tả khóa qua OUT/result set/return value được routine hỗ trợ. Không mặc định thêm `useGeneratedKeys` là đủ để truy xuất mọi khóa được tạo sâu bên trong procedure.

## 12. Cache cần thể hiện đúng tác động của lời gọi

Một procedure ghi dữ liệu không nên bị thay thế bằng một kết quả cache cũ. Với mapped statement ghi như `<update>`, MyBatis có quy tắc flush cache mặc định phù hợp loại lệnh, nhưng vẫn phải xét namespace liên quan.

Với `<select statementType="CALLABLE">`:

- `useCache=false` bỏ cache cấp hai cho lời gọi.
- OUT/INOUT không phù hợp với cơ chế cache cấp hai thông thường; MyBatis có kiểm tra hạn chế đối với kiểu tham số này khi dùng cache.
- Bỏ cấp hai không có nghĩa đã tắt mọi ảnh hưởng cache cục bộ của đường truy vấn.
- Nếu routine có tác động ghi, cần cấu hình dirty/flush/giao dịch phù hợp, không chỉ đổi tên phương thức Java thành “update”.

Procedure có thể sửa nhiều bảng mà MyBatis không phân tích được từ chuỗi `{call ...}`. Các cache ở namespace khác hoặc instance khác vẫn cần chiến lược vô hiệu hóa tương ứng.

## 13. Giao dịch: ai chịu trách nhiệm commit?

Nên xác định một chủ sở hữu giao dịch rõ ràng. Trong ví dụ chính, Spring mở giao dịch, procedure thực hiện SQL nhưng không tự commit, rồi Spring quyết định commit/rollback.

Một số routine hoặc cơ chế vendor có thể tự commit, dùng giao dịch tự trị hoặc tạo tác động ngoài phạm vi giao dịch của caller. Khi đó rollback từ Spring không mặc định hủy được mọi tác động.

Cần kiểm tra đặc biệt:

- Procedure có lệnh commit/rollback bên trong không.
- Cơ sở dữ liệu có cho phép các lệnh đó trong ngữ cảnh caller đang dùng không.
- Các bảng/tác vụ bên trong có tính giao dịch phù hợp không.
- Routine có gửi thông báo hoặc gọi dịch vụ ngoài không.
- Việc bắt lỗi trong procedure có biến lỗi thành mã OUT không.

Không coi gọi procedure là một “hộp đen tự nguyên tử”. Nó cần một contract giao dịch được kiểm thử như SQL ở mapper.

Rollback JDBC cũng không hoàn nguyên các thuộc tính OUT đã được điền trong bean Java. Đối tượng `call` có thể còn giá trị dù giao dịch sau đó bị rollback; trạng thái đó không phải bằng chứng dữ liệu đã được lưu.

## 14. Khác biệt giữa các vendor

| Vendor | Điểm cần xác minh |
|---|---|
| SQL Server | Schema procedure, tham số OUTPUT, return status, result set và thông báo update count |
| Oracle | Tên schema/package/routine, kiểu NUMBER/DATE, OUT cursor và result mapping |
| PostgreSQL | Phân biệt function/procedure và cách driver xử lý JDBC escape, gồm cấu hình `escapeSyntaxCallMode` khi liên quan |
| MySQL | Chữ ký routine, IN/OUT/INOUT và cách JDBC driver hỗ trợ metadata/kết quả |

Cú pháp `{call ...}` là điểm xuất phát JDBC, không bảo đảm routine ở các vendor có DDL và semantics giống nhau.

Có thể dùng statement theo `databaseId` để tách lời gọi vendor:

```xml
<update id="reserveStock"
        databaseId="sqlserver"
        statementType="CALLABLE">
    {call dbo.reserve_stock(...)}
</update>

<update id="reserveStock"
        databaseId="oracle"
        statementType="CALLABLE">
    {call warehouse_pkg.reserve_stock(...)}
</update>
```

Dấu `...` ở đây rút gọn các binding đã được định nghĩa theo chữ ký thực tế, không phải code để chạy nguyên trạng. Từng biến thể cần đúng JDBC type, mode và hợp đồng output của vendor tương ứng.

Đặt cùng ID chỉ giữ cách gọi Java ổn định; nó không tự làm hai procedure có cùng ý nghĩa nghiệp vụ.

## 15. Kiểm thử hợp đồng procedure

Với ví dụ `reserve_stock`, cần ít nhất:

| Trường hợp | Kỳ vọng |
|---|---|
| Đủ hàng | OUT resultCode 0, remaining đúng, dữ liệu giảm khi commit |
| Không đủ hàng | Mã không thành công, remaining theo contract, không cấp vượt lượng |
| SKU không tồn tại | Không báo giữ thành công |
| Quantity không hợp lệ | Bị từ chối theo contract ứng dụng/database |
| Lỗi SQL bên trong | Ngoại lệ hoặc mã lỗi được xử lý đúng, không tiếp tục như thành công |
| Ghi khác sau procedure bị lỗi | Tác động procedure rollback nếu thuộc cùng giao dịch như thiết kế |
| OUT null | Bean biểu đạt được và service kiểm tra theo contract |
| Hai lời gọi đồng thời | Điều kiện nghiệp vụ vẫn được giữ |
| Result set đi kèm | Mapping và thứ tự kết quả đúng |
| Bản đóng gói/runtime driver | Chữ ký/cú pháp gọi hoạt động ở môi trường triển khai |

Sau rollback, đọc lại bằng ngữ cảnh độc lập để xác nhận dữ liệu thật. Không chỉ nhìn output bean.

Dùng cơ sở dữ liệu/driver đại diện. Mock mapper không xác nhận tham số được đăng ký đúng vị trí, JDBC type hay behavior của procedure.

## 16. Các lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Lỗi bind OUT hoặc thiếu JDBC type | Đã khai báo `mode`, `jdbcType` đúng chưa? |
| OUT không được điền | Property/setter, đường dẫn tham số và thứ tự binding có đúng không? |
| Procedure chạy nhưng mã đọc sai | Có đảo tham số hoặc nhầm update count với OUT không? |
| Không tìm thấy routine | Schema/package, chữ ký, quyền gọi và loại function/procedure |
| Result set rỗng/sai cấu trúc | Result map và các kết quả trung gian của routine |
| Lỗi cache với OUT/INOUT | Kiểm tra `useCache` và cơ chế cache của statement CALLABLE |
| Spring rollback nhưng dữ liệu vẫn còn | Routine có tự commit/tác động ngoài giao dịch không? |
| Chỉ lỗi trên một vendor | Cú pháp JDBC escape, JDBC type và khả năng driver khác nhau |
| Output đúng nhưng response nghiệp vụ vẫn sai | Service chưa chuyển mã kết quả thành quyết định nghiệp vụ phù hợp |

Khi chẩn đoán, giữ một mẫu gọi procedure tối thiểu với cùng JDBC driver và kiểm tra lần lượt signature, thứ tự tham số rồi mapping. Không sửa ngẫu nhiên `javaType` hoặc `mode` chỉ để qua lỗi khởi tạo.

## 17. Nguyên tắc áp dụng

Khai báo `CALLABLE` cùng cú pháp gọi và danh sách tham số chính xác; dùng bean riêng cho output; phân biệt rõ mã OUT, result set, return value và update count. Để giao dịch có chủ sở hữu rõ ràng và kiểm thử cả commit lẫn rollback trên database mục tiêu.

Khi hỗ trợ nhiều vendor, tách lời gọi bằng `databaseId` nếu cần nhưng giữ hợp đồng Java tương đương. Stored procedure vẫn là một phần của đường truy cập dữ liệu MyBatis: cần mapping, quản lý tài nguyên, cache và xử lý lỗi rõ ràng như các statement khác.