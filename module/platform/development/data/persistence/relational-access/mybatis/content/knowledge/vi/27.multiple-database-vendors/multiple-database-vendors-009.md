# Tham số IN, OUT và INOUT trong lời gọi thủ tục

Khi gọi stored procedure bằng MyBatis, một tham số có thể được gửi vào, nhận ra hoặc tham gia cả hai chiều. MyBatis biểu đạt hướng truyền bằng `mode=IN`, `mode=OUT` và `mode=INOUT`, kết hợp `statementType="CALLABLE"` để thực thi qua JDBC `CallableStatement`.

Điểm cần nhớ là output parameter thường được ghi trở lại đối tượng tham số sau khi lời gọi hoàn tất. Nó không tự trở thành giá trị trả về của phương thức mapper. Một `int` trả về từ mapper update cũng không mặc định là mã OUT hoặc giá trị RETURN của thủ tục.

## 1. Ba hướng tham số

| Mode | Đầu vào được gửi cho thủ tục? | Giá trị được nhận lại? |
|---|---|---|
| `IN` | Có | Không theo cơ chế output parameter |
| `OUT` | Không dùng như giá trị đầu vào thông thường | Có |
| `INOUT` | Có | Có, ghi lại vào property tương ứng |

`IN` là mode mặc định trong mapping tham số MyBatis, nhưng viết tường minh có thể giúp lời gọi thủ tục dễ đọc hơn.

Ví dụ hợp đồng:

```text
requested: IN       - số lượng muốn cấp
budget:    INOUT    - ngân sách ban đầu, sau đó là ngân sách còn lại
status:    OUT      - kết quả ACCEPTED, REJECTED hoặc INVALID
```

Với `requested=3`, `budget=10`, thủ tục có thể trả `budget=7`, `status=ACCEPTED`. Giá trị budget ban đầu và budget sau gọi là hai trạng thái của cùng tham số INOUT.

## 2. Hướng tham số khác với kiểu dữ liệu

Một khai báo hoàn chỉnh có thể gồm:

```xml
#{budget,
  mode=INOUT,
  javaType=java.lang.Integer,
  jdbcType=INTEGER}
```

| Thành phần | Vai trò |
|---|---|
| `budget` | Đường dẫn property trên đối tượng tham số |
| `mode` | Hướng truyền |
| `javaType` | Kiểu Java phục vụ mapping/TypeHandler khi cần xác định rõ |
| `jdbcType` | Kiểu JDBC để bind hoặc đăng ký output parameter |

Đối với OUT/INOUT, `jdbcType` là thông tin quan trọng để `CallableStatement` đăng ký tham số nhận ra. Không bỏ nó rồi kỳ vọng MyBatis luôn suy được từ khai báo thủ tục trong DB.

`javaType` càng cần rõ khi tham số là `Map` hoặc không có metadata property cụ thể. Nó không thay thế `jdbcType`, và `mode=OUT` không tự xác định output là số, chuỗi hay cursor.

## 3. Một thủ tục minh họa cụ thể trên MySQL

Ví dụ sau chỉ tính ngân sách, không ghi bảng và không tự commit:

```sql
DELIMITER //
CREATE PROCEDURE calculate_allocation(
    IN p_requested INT,
    INOUT p_budget INT,
    OUT p_status VARCHAR(20)
)
BEGIN
    IF p_requested IS NULL OR p_requested < 0
       OR p_budget IS NULL OR p_budget < 0 THEN
        SET p_budget = 0;
        SET p_status = 'INVALID';
    ELSEIF p_requested <= p_budget THEN
        SET p_budget = p_budget - p_requested;
        SET p_status = 'ACCEPTED';
    ELSE
        SET p_status = 'REJECTED';
    END IF;
END//
DELIMITER ;
```

`DELIMITER` là lệnh của công cụ client hỗ trợ cú pháp đó, không phải phần SQL cần gửi nguyên trong mapper JDBC. Khi tạo thủ tục bằng migration tool, dùng cách phân tách statement mà công cụ đó yêu cầu.

Đây là DDL MySQL minh họa. Oracle, SQL Server và PostgreSQL có cách định nghĩa thủ tục/hàm khác nhau; MyBatis không chuyển đổi phần thân thủ tục giữa các hệ quản trị.

## 4. Dùng DTO có thể ghi lại output

```java
package com.example.procedure;

public class AllocationCall {
    private Integer requested;
    private Integer budget;
    private String status;

    public Integer getRequested() { return requested; }
    public void setRequested(Integer requested) {
        this.requested = requested;
    }
    public Integer getBudget() { return budget; }
    public void setBudget(Integer budget) { this.budget = budget; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

DTO có setter cho các property OUT/INOUT. Dùng wrapper như `Integer` nếu null là giá trị hợp lệ hoặc cần nhận biết đầu vào chưa được cung cấp.

Một record bất biến không phải lựa chọn trực tiếp thuận tiện cho hợp đồng MyBatis cần ghi output trở lại property sau execute. Có thể dùng một đối tượng lời gọi mutable ở tầng persistence rồi chuyển kết quả sang DTO bất biến của service/API.

Không dùng chung một `AllocationCall` giữa nhiều luồng hoặc nhiều request; mỗi lời gọi cần trạng thái đầu vào/output riêng.

## 5. Mapper CALLABLE với IN, OUT và INOUT

Interface:

```java
package com.example.procedure;

public interface AllocationMapper {
    void calculate(AllocationCall call);
}
```

XML:

```xml
<mapper namespace="com.example.procedure.AllocationMapper">
    <update id="calculate" statementType="CALLABLE" flushCache="true">
        {call calculate_allocation(
            #{requested,mode=IN,jdbcType=INTEGER},
            #{budget,mode=INOUT,javaType=java.lang.Integer,jdbcType=INTEGER},
            #{status,mode=OUT,javaType=java.lang.String,jdbcType=VARCHAR}
        )}
    </update>
</mapper>
```

Trình tự chính:

1. MyBatis tạo `CallableStatement` từ SQL của mapped statement.
2. Đăng ký output cho OUT/INOUT theo JDBC type.
3. Bind giá trị đầu vào cho IN/INOUT.
4. Thực thi lời gọi.
5. Đọc output và ghi về property `budget`, `status` trên đối tượng `call`.

Ví dụ dùng `<update>` vì không yêu cầu trả một tập dòng truy vấn. Mapper trả `void`, nên không diễn giải update count của JDBC thành kết quả nghiệp vụ.

Lời gọi:

```java
AllocationCall call = new AllocationCall();
call.setRequested(3);
call.setBudget(10);

mapper.calculate(call);

System.out.println(call.getBudget()); // 7
System.out.println(call.getStatus()); // ACCEPTED
```

Ví dụ giả định executor thực thi lời gọi ngay, chẳng hạn SIMPLE. Không coi BATCH executor là thay thế tương đương cho thủ tục có output; driver và cơ chế batch có các giới hạn cần kiểm chứng riêng.

## 6. Vị trí tham số trong lời gọi phải khớp khai báo DB

Các tên property Java không tự biến lời gọi thành named-parameter invocation của DB. MyBatis/JDBC vẫn bind các vị trí `?` theo thứ tự xuất hiện trong câu gọi.

Trong ví dụ:

```text
Vị trí 1 -> requested -> IN
Vị trí 2 -> budget    -> INOUT
Vị trí 3 -> status    -> OUT
```

Đổi thứ tự hai placeholder mà không đổi chữ ký thủ tục có thể gây lỗi kiểu dữ liệu hoặc nhận giá trị sai.

Tên `requested` không cần giống tên `p_requested` trong thủ tục, nhưng hướng truyền, vị trí và kiểu phải tương thích. Đối chiếu cả schema/package của thủ tục khi có các tên trùng nhau hoặc overload ở DB.

Không nhận tên thủ tục tùy ý từ request rồi nội suy vào SQL. Hãy định nghĩa các lời gọi được hỗ trợ trong mapper và bind dữ liệu nghiệp vụ bằng `#{...}`.

## 7. Khi dùng @Param hoặc Map

Nếu interface thay thành:

```java
void calculate(
    @org.apache.ibatis.annotations.Param("call") AllocationCall call
);
```

XML cần đường dẫn tương ứng:

```xml
#{call.requested,mode=IN,jdbcType=INTEGER}
#{call.budget,mode=INOUT,javaType=java.lang.Integer,jdbcType=INTEGER}
#{call.status,mode=OUT,javaType=java.lang.String,jdbcType=VARCHAR}
```

Không thêm `@Param("call")` mà vẫn giữ mọi property như thể đối tượng còn là root trực tiếp.

Có thể dùng một map mutable:

```java
Map<String, Object> args = new java.util.HashMap<>();
args.put("requested", 3);
args.put("budget", 10);
// status có thể được MyBatis ghi vào sau execute.
```

Với map, khai báo `javaType` tường minh cho output giúp tránh sự mơ hồ khi giá trị ban đầu không có hoặc null. DTO thường dễ bảo trì hơn khi thủ tục có nhiều tham số vì tên và kiểu được thể hiện trong một hợp đồng Java.

Không dùng map bất biến nếu MyBatis cần ghi output vào nó.

## 8. Null cần có ý nghĩa ở cả ba tầng

Một IN null, một OUT chưa được gán và một INOUT null là các trường hợp khác nhau:

- IN null được bind làm đầu vào theo kiểu JDBC đã xác định.
- OUT không cần một giá trị khởi tạo có nghĩa trong Java, nhưng cần nơi nhận kết quả.
- INOUT null vừa là đầu vào null vừa có thể nhận output sau xử lý.

Thủ tục cần quy định cách xử lý null. Wrapper Java giúp giữ trạng thái đó, nhưng không tự quyết định null có hợp lệ hay không.

Nếu kết quả số có thể null, không chuyển ngay sang primitive mà bỏ qua kiểm tra. Driver/handler cũng cần phân biệt null với 0 theo đúng kiểu.

Với chuỗi, kiểm tra thêm rỗng, null, Unicode và kích thước output thực tế. Cách một DB hoặc driver xử lý các giá trị này không nhất thiết giống vendor khác.

## 9. OUT parameter khác result set và giá trị RETURN

Một lời gọi thủ tục có thể tạo nhiều loại đầu ra:

| Loại | Cách hiểu |
|---|---|
| OUT/INOUT parameter | Giá trị ở vị trí tham số đã đăng ký output |
| Result set | Một hoặc nhiều tập dòng cần result mapping tương ứng |
| Update count | Số dòng ảnh hưởng hoặc trạng thái update count theo JDBC/driver |
| Function return/procedure return code | Giá trị trả ở vị trí/cú pháp riêng theo DB và JDBC |

Đặt mapper trả `int` không tự chọn một OUT integer làm giá trị trả về. Với đường update, `int` thường là update count mà executor trả, không phải `status` hoặc `returnCode` trong DTO.

Một hàm theo JDBC có thể dùng dạng escape tương tự:

```text
{? = call function_name(?) }
```

Vị trí đầu là giá trị nhận về, làm thay đổi chỉ số các tham số còn lại. Cách gọi hàm, thủ tục và return code cần được xác định theo vendor/driver, không đổi `{call ...}` thành dạng đó chỉ vì muốn mapper trả một số.

Nếu thủ tục trả bảng dữ liệu, cần cấu hình result map/result set phù hợp. OUT cursor của một số DB còn có yêu cầu JDBC type, result mapping và vòng đời riêng; nó không tương đương một OUT VARCHAR lớn.

## 10. Kiểu số và numericScale cho output

Ví dụ output thập phân:

```xml
#{total,
  mode=OUT,
  javaType=java.math.BigDecimal,
  jdbcType=DECIMAL,
  numericScale=2}
```

`numericScale` có thể tham gia cách đăng ký tham số số qua JDBC. Nó không thay thế định nghĩa precision/scale của thủ tục, kiểu DB hoặc quy tắc làm tròn nghiệp vụ.

Cần kiểm tra giá trị lớn, phần lẻ, null và hành vi đọc lại trên từng driver. Không đổi sang `double` chỉ để tránh khai báo output chính xác, vì có thể làm mất tính chính xác thập phân.

Với kiểu vendor-specific như array, object hoặc cursor, chỉ ghi `javaType` không đủ. Cần JDBC type/TypeHandler và hợp đồng hỗ trợ của driver phù hợp.

## 11. Cache và lời gọi thủ tục có output hoặc tác dụng ghi

Cache kết quả SELECT không có cùng hợp đồng với việc thực thi một thủ tục có output. Trong MyBatis, cache cấp hai không hỗ trợ lưu lời gọi stored procedure có OUT parameter như một truy vấn cache thông thường; cần đặt `useCache=false` cho đường SELECT CALLABLE tương ứng.

Nếu dùng `<select statementType="CALLABLE">` cho một thủ tục có ghi dữ liệu hoặc cần thực thi lại mỗi lần, còn phải xét local cache. `useCache=false` không tắt local cache. Một yêu cầu flush phù hợp giúp không thay lần gọi thực tế bằng kết quả cũ trong session.

Ví dụ chính dùng `<update>` nên đi qua đường thao tác ghi của executor: local cache được xóa, và `flushCache=true` yêu cầu invalidation cache liên quan theo cấu hình. Điều này vẫn không làm MyBatis tự nhận diện mọi bảng mà thủ tục tác động.

Nếu thủ tục thay đổi các bảng đang được cache ở namespace khác, cần chính sách invalidation rõ ràng. Nội dung bên trong DB không tự cung cấp bản đồ phụ thuộc cache cho MyBatis.

## 12. Giao dịch Spring và output không phải cùng một mốc

Trong Spring, mapper CALLABLE nên dùng cùng template/factory/datasource với transaction manager của ca sử dụng:

```java
@Transactional(transactionManager = "appTransactionManager")
public AllocationResult calculate(int requested, int budget) {
    AllocationCall call = new AllocationCall();
    call.setRequested(requested);
    call.setBudget(budget);

    mapper.calculate(call);

    return new AllocationResult(call.getBudget(), call.getStatus());
}
```

`AllocationResult` ở đây là DTO kết quả của service. Thủ tục ví dụ chỉ tính toán, nhưng với thủ tục ghi dữ liệu cần phân biệt:

```text
Đã nhận OUT status
    không đồng nghĩa
Giao dịch nghiệp vụ đã commit thành công
```

Lỗi còn có thể xuất hiện ở bước sau hoặc khi transaction hoàn tất. Các property Java đã được gán output cũng không tự trở lại giá trị cũ nếu JDBC rollback.

Nếu thủ tục trả mã lỗi nghiệp vụ qua OUT thay vì ném lỗi DB, Spring không tự hiểu mã đó phải làm rollback. Service cần diễn giải kết quả và ném lỗi/đánh dấu rollback theo hợp đồng phù hợp.

Không tự gọi commit/rollback trên `SqlSessionTemplate`. Đồng thời, cần biết thủ tục có tự commit, dùng transaction tự trị hoặc thao tác trên tài nguyên khác hay không; những semantics đó có thể vượt phạm vi rollback mà Spring bên ngoài quản lý.

## 13. Khác biệt vendor cần kiểm chứng

| Khía cạnh | Điều cần kiểm tra |
|---|---|
| Procedure và function | DB phân biệt thế nào, JDBC cần cú pháp nào? |
| Escape call syntax | Driver xử lý `{call ...}` ra sao với đối tượng được gọi? |
| Chữ ký | Vị trí, mode, overload, schema/package |
| Kiểu dữ liệu | Boolean, số, ngày giờ, chuỗi và kiểu vendor-specific |
| Output | Giá trị trả qua OUT, return code, result set hay kết hợp? |
| Update counts | Có nhiều update count/result set trước output không? |
| Giao dịch | Có commit nội bộ hoặc yêu cầu transaction đặc biệt không? |
| Driver options | Có lựa chọn ảnh hưởng cách phân biệt call procedure/function không? |

Một lời gọi chạy trên MySQL không chứng minh nó chạy tương đương trên Oracle hoặc PostgreSQL. Tách statement theo vendor khi cần, nhưng giữ hợp đồng service rõ ràng và kiểm tra cả giá trị lẫn tác dụng dữ liệu.

## 14. Không tái sử dụng output cũ sau lỗi

Nếu gọi lại cùng DTO sau một lần thất bại, một số property có thể vẫn mang output của lần trước hoặc chỉ được gán một phần trước khi lỗi xuất hiện.

Do đó:

- Tạo đối tượng lời gọi mới cho mỗi thao tác độc lập khi có thể.
- Không đọc output sau exception như thể đó là kết quả thành công đầy đủ.
- Không dùng cùng DTO mutable giữa các luồng.
- Khi retry transaction, chuẩn bị lại đầu vào/INOUT theo ý định gốc, không lấy nhầm output dở dang làm đầu vào mới.

Trong ví dụ budget, retry với budget đã bị giảm ở lần gọi trước có thể làm phép tính lặp lại sai, ngay cả khi phần DB đã rollback. Trạng thái Java và trạng thái transaction là hai vòng đời khác nhau.

## 15. Kiểm thử lời gọi hai chiều

Một bộ kiểm thử tích hợp nên có:

| Ca | Điều cần xác minh |
|---|---|
| IN bình thường | Thủ tục nhận đúng giá trị theo vị trí |
| OUT không khởi tạo | Property được gán đúng sau execute |
| INOUT | Đầu vào được dùng và output ghi lại đúng |
| Null | Không nhầm null với 0/false/rỗng ngoài hợp đồng |
| Chuỗi/số biên | Không cắt dữ liệu hoặc làm tròn ngoài dự kiến |
| Mã nghiệp vụ thất bại | Service diễn giải đúng và quyết định transaction phù hợp |
| Lỗi JDBC/thủ tục | Không dùng output cũ hoặc báo thành công giả |
| Gọi lặp trong cùng session | Không bị cache thay thế thực thi ngoài ý muốn |
| Nhiều vendor/driver | Cú pháp, kiểu và transaction đúng trên từng môi trường hỗ trợ |

Với thủ tục có ghi, kiểm tra dữ liệu bằng transaction/session mới sau khi lời gọi service hoàn tất. Unit test chỉ gán output lên mock DTO không thể chứng minh `CallableStatement` đã đăng ký đúng kiểu hoặc driver đọc output đúng.

IN, OUT và INOUT là một hợp đồng truyền dữ liệu hai chiều. Để dùng đúng với MyBatis, hãy khai báo CALLABLE, khớp vị trí và JDBC type, cung cấp nơi nhận output có thể ghi được, rồi tách rõ output parameter với result set, update count và kết quả commit của giao dịch.