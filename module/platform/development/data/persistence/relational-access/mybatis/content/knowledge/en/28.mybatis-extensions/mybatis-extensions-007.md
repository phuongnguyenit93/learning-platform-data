# Nguy cơ thay đổi SQL nhưng không đồng bộ tham số hoặc cache key

MyBatis cho phép ứng dụng Java tự kiểm soát SQL trong khi vẫn ánh xạ tham số và kết quả qua Mapper, `SqlSession`, `resultMap` và `TypeHandler`. Khi mở rộng MyBatis bằng plugin, việc sửa được chuỗi SQL chỉ là một phần của công việc. Câu lệnh thực thi còn phụ thuộc vào thứ tự tham số, cách tìm giá trị, ngữ cảnh SQL động và danh tính mà các tầng cache sử dụng.

Một thay đổi thiếu đồng bộ có thể gây lỗi rõ ràng như thiếu tham số JDBC. Nguy hiểm hơn, truy vấn có thể chạy thành công nhưng lọc sai dữ liệu hoặc trả kết quả từ cache của một ngữ cảnh khác. Bài này phân tích các rủi ro đó và cách thiết kế thay đổi nhất quán.

## 1. Một truy vấn không chỉ là chuỗi SQL

Đối với truy vấn dùng `PreparedStatement`, cần nhìn ít nhất các thành phần sau:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| SQL cuối cùng | Cấu trúc câu lệnh đưa cho JDBC | `WHERE tenant_id = ? AND status = ?` |
| `ParameterMapping` | Thứ tự, tên và quy tắc bind của tham số | Vị trí 1 là tenant, vị trí 2 là status |
| Đối tượng tham số | Dữ liệu đầu vào của Mapper | Map, DTO hoặc giá trị đơn |
| Additional parameters | Giá trị được bổ sung trong quá trình dựng SQL động | Biến vòng lặp `<foreach>`, biến `<bind>` |
| `CacheKey` | Danh tính dùng để tra cứu kết quả cache | Mapped statement, SQL, tham số và các thành phần liên quan |
| Ngữ cảnh thực thi | Các yếu tố có thể làm thay đổi kết quả | Tenant, phân trang, datasource, quyền truy cập |

`BoundSql` chứa SQL đã được dựng cùng danh sách `ParameterMapping`, đối tượng tham số và additional parameters. Tuy nhiên, khóa cache không nằm sẵn bên trong `BoundSql`. Executor tạo khóa từ nhiều thông tin, trong đó có nội dung của `BoundSql`.

Có thể mô tả yêu cầu nhất quán bằng hai điều kiện:

```text
SQL cuối cùng + mapping + nguồn giá trị
    phải tạo ra đúng các giá trị JDBC theo đúng vị trí.

CacheKey
    phải phân biệt mọi khác biệt có thể làm kết quả truy vấn thay đổi.
```

Không có một thao tác sửa field SQL nào tự bảo đảm cả hai điều kiện này.

## 2. Vòng đời thực thi giải thích vì sao thời điểm can thiệp quan trọng

Với luồng truy vấn thông thường, một mô hình khái quát là:

```mermaid
flowchart TD
    A[Mapper và tham số đầu vào] --> B[Dựng BoundSql từ SqlSource]
    B --> C[Tạo CacheKey]
    C --> D{Tra cứu cache}
    D -- Có kết quả phù hợp --> E[Trả kết quả cache]
    D -- Cần truy vấn --> F[Chuẩn bị JDBC statement]
    F --> G[Bind tham số theo ParameterMapping]
    G --> H[Thực thi SQL và ánh xạ kết quả]
    H --> I[Cập nhật cache theo chính sách]
    I --> J[Trả kết quả]
```

Trong cấu hình có cache decorator, đường đi cụ thể còn liên quan đến second-level cache và local cache. Điều quan trọng ở đây là khóa cache có thể đã được tạo, và một tầng cache có thể đã trả kết quả, trước khi `StatementHandler.prepare(...)` được gọi.

Nếu plugin sửa SQL ở bước chuẩn bị statement:

- Cache hit có thể khiến plugin không chạy.
- Cache miss có thể thực thi SQL mới nhưng lưu kết quả dưới khóa được tạo cho SQL cũ.
- Lần truy vấn sau có thể lấy lại kết quả đó mà không đi qua bước sửa SQL.

Do vậy, một plugin thêm tenant hoặc điều kiện quyền truy cập tại `prepare(...)` không thể chỉ dựa vào việc “câu SQL gửi xuống database nhìn đúng” để chứng minh tính đúng đắn.

## 3. Lỗi thứ nhất: thay số lượng dấu ? nhưng không sửa mapping

Giả sử Mapper ban đầu sinh:

```sql
SELECT id, total_amount
FROM orders
WHERE status = ?
```

Mapping tương ứng:

```text
JDBC index 1 → property status → giá trị OPEN
```

Plugin đổi SQL thành:

```sql
SELECT id, total_amount
FROM orders
WHERE tenant_id = ? AND status = ?
```

Nhưng vẫn giữ danh sách mapping cũ. MyBatis chỉ biết bind `status` vào vị trí 1, trong khi SQL mới cần tenant ở vị trí đó và status ở vị trí 2.

Kết quả có thể là lỗi thiếu tham số, lỗi chuyển kiểu hoặc lỗi của driver khi thực thi. Nếu driver chỉ báo ở giai đoạn execute, stack trace thường khiến người đọc tưởng câu SQL hoặc dữ liệu nghiệp vụ có vấn đề, dù nguyên nhân là plugin làm lệch cấu trúc bind.

Một nguyên tắc cần giữ là số lượng và thứ tự các vị trí bind của SQL cuối cùng phải tương ứng với mapping và quy tắc parameter mode đang sử dụng. Với callable statement có IN, OUT hoặc INOUT, kiểm tra còn phải xét cách đăng ký và xử lý từng loại tham số.

Không nên tự đếm ký tự `?` trong chuỗi để kiểm tra tính đúng đắn tổng quát: dấu này có thể nằm trong literal, comment hoặc có ý nghĩa riêng trong cú pháp của dialect. Cần hiểu cấu trúc SQL hoặc giới hạn rõ các mẫu câu lệnh được hỗ trợ.

## 4. Lỗi thứ hai: đủ tham số nhưng sai thứ tự

Một trường hợp nguy hiểm hơn là plugin có thêm mapping nhưng đặt ở cuối danh sách:

```text
SQL:
    WHERE tenant_id = ? AND customer_id = ?

Mapping sai:
    index 1 → customerId = 100
    index 2 → tenantId   = 200
```

Nếu cả hai cột đều là số nguyên, câu lệnh có thể chạy bình thường. Nó thực tế tìm tenant 100 và customer 200 thay vì tenant 200 và customer 100.

Không có exception không có nghĩa mapping đã đúng. Việc kiểm chứng phải xét giá trị ở từng vị trí và kết quả nghiệp vụ. Dữ liệu kiểm thử nên cố tình chứa các giá trị có thể hoán đổi để phát hiện lỗi này.

Ví dụ, tạo các hàng:

| tenant_id | customer_id | id |
|---|---|---|
| 200 | 100 | 1 |
| 100 | 200 | 2 |

Truy vấn cho tenant 200, customer 100 phải trả hàng 1. Nếu chỉ kiểm tra số lượng kết quả bằng 1, test vẫn có thể bỏ qua lỗi.

Thứ tự mapping phải tuân theo thứ tự vị trí bind trong SQL cuối cùng, không phải thứ tự field trong DTO, thứ tự key của map hay thứ tự plugin thêm điều kiện.

## 5. Lỗi thứ ba: mapping trỏ đến giá trị không tồn tại hoặc sai nguồn

Thêm một mapping có property `tenantId` không tự tạo ra giá trị tenant. MyBatis vẫn cần resolve property đó từ nguồn tham số phù hợp.

Đối tượng tham số có thể là:

- Một scalar như `Long`.
- Một DTO có getter.
- Một map do `@Param` tạo ra.
- Một map chứa collection hoặc nhiều tham số.
- Một đối tượng có thuộc tính lồng nhau.

Plugin giả định mọi Mapper đều nhận một `Map<String, Object>` rồi ép kiểu sẽ thất bại với DTO hoặc scalar. Plugin giả định có thể bổ sung field vào DTO cũng không giải quyết được record, đối tượng bất biến hoặc DTO được dùng chung.

### 5.1. Additional parameters của SQL động

Ví dụ SQL động:

```xml
<select id="findByIds" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE id IN
  <foreach collection="ids" item="item" open="(" separator="," close=")">
    #{item}
  </foreach>
</select>
```

Khi dựng SQL, MyBatis tạo các tham số phục vụ từng phần tử lặp. Tên cụ thể là chi tiết triển khai; không nên hardcode một mẫu tên nội bộ rồi giả định nó không bao giờ đổi.

Nếu plugin tạo một `BoundSql` mới nhưng chỉ sao chép:

```text
SQL + danh sách ParameterMapping + parameterObject
```

mà bỏ additional parameters, các mapping có thể không còn tìm được giá trị tương ứng. `parameterObject` ban đầu có list `ids` không có nghĩa mọi property nội bộ phục vụ vòng lặp đều tồn tại trực tiếp trên đối tượng đó.

`<bind>` cũng tạo giá trị bổ sung, ví dụ chuỗi mẫu tìm kiếm đã xử lý. Sao chép thiếu chúng có thể làm thay đổi nghĩa truy vấn ngay cả khi không thêm một dấu `?` nào.

### 5.2. Trùng tên cũng là một dạng lỗi

Nếu plugin dùng tên quá chung như `id`, `tenantId` hoặc `limit`, nó có thể vô tình che một additional parameter có sẵn hoặc khiến mapping cũ resolve sang giá trị mới.

Tên dành cho plugin nên có quy ước riêng và được kiểm tra xung đột. Không ghi đè âm thầm. Việc dùng tên có tiền tố giảm nguy cơ nhưng không thay thế bước kiểm tra.

## 6. Minh họa tạo BoundSql đồng bộ cho một mẫu cố định

Đoạn mã dưới đây chỉ minh họa việc tạo một bộ SQL và mapping nhất quán cho **một mẫu SQL cố định đã biết**. Nó không phải bộ viết lại SQL tổng quát và không phải plugin hoàn chỉnh. Ví dụ dùng API MyBatis có `BoundSql.getAdditionalParameters()`.

Giả sử SQL gốc là:

```sql
SELECT id FROM orders WHERE status = ?
```

Mục tiêu là thêm tenant vào trước status:

```java
import java.util.ArrayList;
import java.util.List;

import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.type.JdbcType;

public final class KnownOrderSqlRewrite {
    private static final String ORIGINAL_SQL =
        "SELECT id FROM orders WHERE status = ?";

    private static final String REWRITTEN_SQL =
        "SELECT id FROM orders WHERE tenant_id = ? AND status = ?";

    private static final String TENANT_PARAMETER =
        "__order_plugin_tenant_id";

    private KnownOrderSqlRewrite() {
    }

    public static BoundSql rewrite(
            Configuration configuration,
            BoundSql original,
            long tenantId) {

        if (!ORIGINAL_SQL.equals(original.getSql())) {
            throw new IllegalArgumentException("Unsupported SQL template");
        }

        List<ParameterMapping> oldMappings =
            original.getParameterMappings();

        if (oldMappings.size() != 1
                || !"status".equals(oldMappings.get(0).getProperty())) {
            throw new IllegalArgumentException("Unexpected parameter mapping");
        }

        if (original.hasAdditionalParameter(TENANT_PARAMETER)) {
            throw new IllegalArgumentException("Parameter name collision");
        }

        List<ParameterMapping> newMappings = new ArrayList<>();
        newMappings.add(
            new ParameterMapping.Builder(
                configuration,
                TENANT_PARAMETER,
                Long.class
            )
                .jdbcType(JdbcType.BIGINT)
                .build()
        );
        newMappings.addAll(oldMappings);

        BoundSql rewritten = new BoundSql(
            configuration,
            REWRITTEN_SQL,
            newMappings,
            original.getParameterObject()
        );

        original.getAdditionalParameters().forEach(
            rewritten::setAdditionalParameter
        );
        rewritten.setAdditionalParameter(TENANT_PARAMETER, tenantId);

        return rewritten;
    }
}
```

Những điểm có chủ ý trong ví dụ:

1. Từ chối SQL hoặc mapping ngoài hợp đồng thay vì thử đoán cách viết lại.
2. Tạo danh sách mapping mới, không thêm phần tử trực tiếp vào danh sách gốc.
3. Đặt mapping tenant ở vị trí tương ứng với dấu `?` mới.
4. Giữ additional parameters của SQL gốc.
5. Gắn tenant dưới tên riêng và từ chối xung đột additional parameter.
6. Giữ đối tượng tham số gốc thay vì giả định có thể sửa DTO hoặc map của người gọi.

Trong mã dùng chung, việc kiểm tra xung đột còn cần xét các property và quy ước tham số mà hợp đồng plugin cho phép. Ví dụ cố định ở đây đã giới hạn mapping gốc chỉ có `status`.

Quan trọng: việc tạo `rewritten` chưa khiến MyBatis tự dùng nó. Điểm tích hợp phải đưa đúng `BoundSql` này vào cả quá trình tạo khóa và quá trình thực thi; không được tạo nó rồi vẫn gọi luồng cũ khiến MyBatis dựng lại một `BoundSql` khác.

## 7. CacheKey biểu diễn danh tính truy vấn

Trong cách tạo khóa chuẩn của MyBatis 3, các thành phần quan trọng gồm:

- ID của `MappedStatement`.
- Offset và limit của `RowBounds`.
- Chuỗi SQL từ `BoundSql`.
- Các giá trị tham số tham gia khóa theo quy tắc parameter mapping.
- ID môi trường khi cấu hình có thông tin này.

Các tham số OUT không đóng vai trò như tham số đầu vào thông thường trong việc tạo khóa. Việc resolve giá trị còn xét additional parameters và cách MyBatis xử lý đối tượng tham số.

Có thể hình dung:

```text
K = identity(
    mappedStatementId,
    rowBounds,
    finalSql,
    resolvedInputParameterValues,
    environmentId
)
```

Đây là mô hình giải thích, không phải công thức hash để ứng dụng tự triển khai lại.

Khóa không tự bao gồm mọi giá trị ngoài luồng như tenant trong `ThreadLocal`, HTTP header, biến session ở database hoặc datasource đang được định tuyến. Nếu yếu tố đó thay đổi kết quả nhưng không được thể hiện trong danh tính cache hoặc cách phân tách cache, nguy cơ dùng nhầm kết quả vẫn tồn tại.

Ví dụ hai database vật lý dùng cùng `SqlSessionFactory` và cơ chế định tuyến có thể có cùng ID môi trường. Không được mặc định ID môi trường tự phân biệt mọi database đích. Việc chọn datasource, ranh giới session và phạm vi cache phải được thiết kế cùng nhau.

### 7.1. Tại sao không tự tạo CacheKey bằng SQL mới?

Chỉ làm:

```java
CacheKey key = new CacheKey();
key.update(rewrittenSql);
```

sẽ bỏ nhiều thành phần danh tính, chẳng hạn tham số và mapped statement. Hai lời gọi khác dữ liệu có thể dùng chung khóa.

Nếu cần xây lại khóa trong một đường mở rộng được thiết kế rõ ràng, hãy dùng cơ chế `Executor.createCacheKey(...)` với `MappedStatement`, đối tượng tham số, `RowBounds` và `BoundSql` cuối cùng phù hợp. Tuy nhiên, gọi phương thức này không tự thay khóa mà luồng thực thi đang dùng. Khóa mới phải được truyền vào đúng nhánh truy vấn trước khi tra cache.

## 8. Tình huống tenant: SQL đúng trên database nhưng kết quả vẫn sai

Giả sử Mapper đầu vào chỉ nhận:

```text
status = OPEN
```

Tenant được plugin lấy từ ngữ cảnh luồng và thêm tại `StatementHandler.prepare(...)`.

### Lần 1: tenant A

```text
1. Executor dựng SQL gốc: WHERE status = ?
2. Executor tạo khóa K từ SQL gốc và status OPEN.
3. Cache chưa có K.
4. Plugin sửa SQL thành WHERE tenant_id = ? AND status = ?.
5. Database trả đơn hàng tenant A.
6. Kết quả được ghi nhớ dưới khóa K theo chính sách cache.
```

### Lần 2: tenant B

```text
1. Executor vẫn dựng SQL gốc: WHERE status = ?.
2. status vẫn là OPEN nên khóa vẫn là K trong cùng phạm vi cache.
3. Cache trả kết quả của tenant A.
4. Không có bước prepare, plugin không có cơ hội thêm tenant B.
```

Ở lần 2 có thể không xuất hiện SQL nào trong log JDBC. Điều đó không có nghĩa lỗi biến mất; kết quả sai đã được trả trước khi tới JDBC.

Hệ quả này có thể xuất hiện ở local cache nếu cùng session được sử dụng cho các ngữ cảnh khác nhau. Với second-level cache, phạm vi chia sẻ có thể rộng hơn và thời điểm kết quả trở nên nhìn thấy còn phụ thuộc giao dịch.

### Hai hướng thiết kế đáng tin cậy hơn

- Thể hiện tenant trong Mapper SQL và trong tham số ngay từ đầu, để cả binding lẫn khóa cache chuẩn đều thấy tenant.
- Nếu dùng plugin, đặt việc tạo truy vấn cuối cùng tại điểm mà SQL, tham số và khóa được xác định nhất quán trước mọi tầng cache có liên quan; thiết kế rõ cả cách chọn datasource và ranh giới session.

Làm đúng khóa không thay thế kiểm tra quyền truy cập. Tenant cần đến từ ngữ cảnh đã được xác thực và phân quyền; không tin một giá trị tenant tùy ý do client gửi.

## 9. Vị trí tích hợp: vì sao chỉ chặn query sáu tham số vẫn có thể thiếu?

`Executor` có overload `query(...)` nhận bốn tham số và overload nhận thêm `CacheKey`, `BoundSql`.

Luồng thông thường từ `SqlSession` đi vào overload bốn tham số. Executor có thể tính khóa rồi gọi overload sáu tham số bằng lời gọi nội bộ. Lời gọi trên chính đối tượng không nhất thiết đi qua proxy plugin.

Vì vậy:

- Chỉ đăng ký interceptor cho overload sáu tham số không bảo đảm nó được gọi trong mọi truy vấn Mapper.
- Đăng ký cả hai overload không tự giải quyết việc tạo lại `BoundSql`, tránh chạy hai lần hoặc tương tác với các plugin khác.
- Sửa đối số của một invocation không đồng nghĩa mọi lớp executor hoặc plugin đã thấy cùng SQL và khóa.

Một kiến trúc mở rộng phải xác định rõ đường đi như sau:

```text
Đầu vào truy vấn
    → tạo BoundSql cuối cùng
    → tạo CacheKey từ BoundSql cuối cùng
    → tra cache bằng khóa đó
    → nếu cần thì thực thi đúng BoundSql đó
```

Đây là yêu cầu kiến trúc, không phải hướng dẫn thay một dòng trong interceptor bất kỳ.

Nếu thay `SqlSource` hoặc dựng một `MappedStatement` mới để thay đổi thời điểm sinh SQL, phải bảo toàn cấu hình của statement gốc: ánh xạ kết quả, cache, key generation, timeout, statement type và những thuộc tính liên quan trong phiên bản đang dùng. Một bản sao chỉ giữ ID và SQL có thể làm mất hành vi khác của Mapper.

Đặc biệt, không sửa một `MappedStatement` hoặc cấu hình dùng chung thành dữ liệu riêng của từng request. Nhiều luồng có thể dùng chung các đối tượng cấu hình đó.

## 10. Phân trang và thứ tự plugin tạo thêm ràng buộc

Giả sử plugin tenant thêm điều kiện, sau đó plugin phân trang thêm:

```sql
LIMIT ? OFFSET ?
```

Với một dialect hỗ trợ cú pháp đó, mapping cuối cùng phải tương ứng với thứ tự trong SQL:

```text
1. tenant
2. status
3. limit
4. offset
```

Nếu plugin phân trang chỉ thêm hai mapping vào danh sách mà SQL đã được plugin khác bọc thành subquery hoặc thay đổi vị trí điều kiện, quy tắc “cứ thêm cuối” có thể không còn đúng.

Các điểm cần đồng bộ gồm:

- SQL dữ liệu cuối cùng.
- SQL đếm tổng nếu cơ chế phân trang có sinh truy vấn count.
- Mapping và additional parameters của từng truy vấn.
- Khóa cache của từng truy vấn.
- `RowBounds` còn được áp dụng ở tầng MyBatis hay đã chuyển thành phân trang vật lý.

Nếu SQL đã có `LIMIT/OFFSET` mà `RowBounds` cũ vẫn tiếp tục giới hạn kết quả, ứng dụng có thể phân trang thêm một lần ở tầng đọc. Nếu SQL dùng phân trang nhưng cache key không phản ánh trang, các trang khác nhau có thể lấy chung kết quả.

Truy vấn phân trang còn cần `ORDER BY` xác định, thường gồm tiêu chí nghiệp vụ cùng cột phân biệt khi có giá trị bằng nhau. Đồng bộ cache không làm một thứ tự không ổn định trở nên ổn định.

Thứ tự plugin cần là một phần của hợp đồng được kiểm chứng. Một plugin nhận SQL đã phân trang và một plugin nhận SQL chưa phân trang đang xử lý hai đầu vào khác nhau, dù cùng một lời gọi Mapper.

## 11. Các cách sửa có vẻ nhanh nhưng không giải quyết đủ vấn đề

| Cách làm | Vì sao chưa đủ |
|---|---|
| Chỉ sửa field SQL trong `BoundSql` | Không tự sửa mapping, additional parameters hay khóa cache đã được tạo |
| Thêm một dấu `?` rồi đưa giá trị vào map | Không tự tạo `ParameterMapping`, có thể map không phải dạng tham số thực tế |
| Thay dấu `?` bằng cách nối giá trị vào SQL | Tạo rủi ro cú pháp, escaping, injection và làm lệch mô hình bind |
| Tắt second-level cache | Local cache vẫn có thể tham gia |
| Dùng `useCache=false` trên SELECT | Không tương đương loại bỏ toàn bộ local cache |
| Đổi `localCacheScope` thành STATEMENT | Giảm phạm vi local cache nhưng không sửa sai binding hoặc mọi vấn đề second-level cache |
| Clear cache sau khi chạy SQL | Cache hit có thể đã trả kết quả trước khi SQL được chạy |
| Thêm tenant vào log | Log không thay đổi khóa hoặc dữ liệu được trả |
| Dùng một `CacheKey` mới nhưng không truyền nó vào đường truy vấn | Luồng thực thi vẫn có thể tra hoặc ghi cache bằng khóa cũ |

Khi chọn vô hiệu hóa cache như một phần của thiết kế, cần làm rõ tầng cache nào được tắt và ranh giới session nào còn tồn tại. Đây có thể là một chính sách hợp lệ, nhưng không phải thay thế cho tính nhất quán giữa SQL và tham số.

## 12. Phương án đơn giản: đưa điều kiện vào Mapper ngay từ đầu

Nếu tenant là điều kiện bắt buộc của truy vấn nghiệp vụ, có thể biểu diễn trực tiếp:

```java
List<OrderSummary> findOpenOrders(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

```xml
<select id="findOpenOrders" resultType="com.example.OrderSummary">
  SELECT id, total_amount
  FROM orders
  WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
    AND status = #{status, jdbcType=VARCHAR}
  ORDER BY id
</select>
```

Ứng dụng lấy tenant từ ngữ cảnh đã xác thực, kiểm tra quyền ở tầng phù hợp rồi truyền vào Mapper. SQL, mapping và giá trị đầu vào đều mô tả cùng một điều kiện trước khi MyBatis tạo khóa.

Đối với chuyển đổi một giá trị giữa Java và JDBC, chẳng hạn enum thành mã cột hoặc JSON thành đối tượng, hãy xem xét `TypeHandler`. Không cần viết lại toàn bộ SQL để giải quyết một quy ước kiểu dữ liệu. Tuy vậy, nếu kết quả phụ thuộc thêm vào ngữ cảnh bên ngoài, việc dùng `TypeHandler` cũng không tự khiến ngữ cảnh đó trở thành một phần của cache key.

## 13. Kiểm chứng theo các loại sai lệch

Bộ kiểm chứng cần chứng minh kết quả đúng, không chỉ chứng minh không có exception.

### 13.1. Binding

- Thêm điều kiện ở đầu, giữa và cuối danh sách tham số.
- Có tham số cùng kiểu nhưng giá trị khác nhau để phát hiện hoán đổi.
- DTO, map `@Param`, scalar và thuộc tính lồng nhau nếu plugin tuyên bố hỗ trợ.
- Giá trị null, `jdbcType`, `TypeHandler` riêng và chế độ IN/OUT theo phạm vi hỗ trợ.
- `<foreach>` nhiều phần tử, `<bind>` và SQL động tạo số mapping khác nhau.

Có thể quan sát JDBC binding qua cơ chế phù hợp trong môi trường kiểm thử. Nếu ghi giá trị ra log, chỉ dùng dữ liệu kiểm thử và giữ quy tắc bảo vệ dữ liệu của dự án.

### 13.2. Cache

| Kịch bản | Kết quả mong đợi |
|---|---|
| Cùng tenant, cùng tham số, lặp trong một session | Dữ liệu đúng dù lần sau có thể dùng local cache |
| Khác tenant, cùng tham số còn lại, cùng session | Không trả chéo dữ liệu |
| Khác tenant, khác session, bật second-level cache | Không trả chéo dữ liệu sau các ranh giới giao dịch phù hợp |
| Cùng tenant, khác trang | Kết quả thuộc đúng trang |
| Cùng SQL gốc nhưng plugin tạo SQL cuối khác nhau | Không nhầm kết quả giữa các biến thể |
| Có cache hit trước bước chuẩn bị statement | Chính sách truy vấn vẫn được bảo đảm |

Để kiểm tra second-level cache, phải đưa giao dịch và cấu hình namespace vào kịch bản; không kết luận dựa trên hai lời gọi chưa đi qua các ranh giới cần thiết để cache chia sẻ kết quả.

### 13.3. Đồng thời và thứ tự plugin

Chạy nhiều ngữ cảnh cùng lúc để phát hiện việc plugin lưu tenant hoặc danh sách mapping vào field dùng chung. Mỗi invocation cần dữ liệu riêng; cấu hình dùng chung nên bất biến.

Kiểm chứng kết hợp với plugin phân trang, tracing hoặc biến đổi SQL khác. Quan sát cả SQL cuối, các giá trị bind theo vị trí, khóa trong phạm vi kiểm thử và dữ liệu trả về. Tránh đưa toàn bộ tham số hoặc nội dung khóa vào log production vì chúng có thể chứa dữ liệu nhạy cảm.

### 13.4. Hành vi ngoài phạm vi phải rõ ràng

Một plugin chỉ hỗ trợ SELECT đơn giản nên từ chối hoặc bỏ qua một cách có chủ ý các dạng ngoài hợp đồng. Nếu điều kiện tenant là bắt buộc cho an toàn dữ liệu, bỏ qua âm thầm là không phù hợp; cần ngăn thực thi khi không thể áp dụng điều kiện đúng.

Các cấu trúc như UNION, CTE, subquery, alias, JOIN và cú pháp riêng của database khiến thay chuỗi đơn giản dễ sai. Việc chọn bộ phân tích SQL hoặc giới hạn mẫu câu lệnh cần xuất phát từ phạm vi hỗ trợ cụ thể.

## 14. Các bất biến cần giữ khi mở rộng MyBatis

Một phép biến đổi truy vấn đáng tin cậy cần duy trì đồng thời:

1. SQL cuối cùng đúng nghĩa nghiệp vụ và đúng dialect.
2. Mỗi vị trí bind có mapping đúng thứ tự, đúng kiểu và resolve được giá trị.
3. Additional parameters của SQL động được giữ hoặc chuyển đổi có chủ ý.
4. Khóa dùng để tra và ghi cache phản ánh chính truy vấn cuối cùng được thực thi.
5. Không có đường cache hit nào bỏ qua một điều kiện bắt buộc chưa được biểu diễn trong danh tính truy vấn.
6. Đối tượng cấu hình và dữ liệu giữa các request không bị sửa dùng chung ngoài ý muốn.

Khi chưa chứng minh được các bất biến đó, việc câu SQL chạy đúng trong một lần cache miss chưa đủ. Thiết kế Mapper rõ ràng và tham số tường minh thường giúp giữ các thành phần nhất quán; plugin chỉ nên đảm nhận phép biến đổi có hợp đồng, phạm vi và kiểm chứng cụ thể.