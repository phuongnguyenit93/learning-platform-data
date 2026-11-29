# Danh sách cho phép đối với tên cột, bảng và hướng sắp xếp

MyBatis giúp bind giá trị bằng `#{...}`, nhưng tên bảng, tên cột và từ khóa như `ASC`, `DESC` là thành phần cấu trúc của SQL. Chúng không thể được xử lý giống một giá trị tìm kiếm thông thường.

Nếu ứng dụng cho client gửi nguyên tên cột hoặc một đoạn `ORDER BY` rồi đưa vào `${...}`, dữ liệu bên ngoài có thể trở thành cú pháp SQL. Cách kiểm soát phù hợp là nhận một lựa chọn nghiệp vụ, kiểm tra nó theo danh sách cho phép của từng use case, rồi ánh xạ sang những đoạn SQL do server sở hữu.

## 1. Bind giá trị khác với chọn cấu trúc SQL

Ví dụ an toàn về mặt bind giá trị:

```xml
WHERE customer_id = #{customerId}
```

MyBatis tạo vị trí tham số JDBC và truyền giá trị riêng. Ký tự đặc biệt trong giá trị không được dùng như cấu trúc của câu lệnh theo cách nối chuỗi trực tiếp.

Nhưng:

```xml
ORDER BY #{sortColumn}
```

không có nghĩa “chọn cột có tên nằm trong sortColumn”. Database có thể coi đó là một giá trị hằng hoặc không chấp nhận cú pháp tùy vị trí. Tương tự, tên bảng không được bind như một giá trị:

```xml
FROM #{tableName}
```

Cách thay trực tiếp:

```xml
ORDER BY ${sortColumn} ${direction}
```

lại đưa nội dung vào văn bản SQL. Nếu hai biến này lấy nguyên từ request, client không còn chỉ chọn cột và chiều sắp xếp; client đang tác động vào cú pháp.

| Loại đầu vào | Cách xử lý |
|---|---|
| ID, trạng thái, số tiền, ngày tháng | Kiểm tra kiểu/nghiệp vụ và bind bằng `#{...}` |
| Khóa chọn trường sắp xếp | Ánh xạ qua allowlist của use case |
| Chiều sắp xếp | Chỉ chấp nhận các lựa chọn hữu hạn như ASC/DESC |
| Tập dữ liệu hoặc bảng vật lý | Chọn qua API/registry do server kiểm soát và kiểm tra quyền |
| Biểu thức SQL bất kỳ từ client | Không nhận như tham số truy vấn nghiệp vụ thông thường |

Allowlist là danh sách các lựa chọn được phép, không chỉ là một biểu thức kiểm tra xem chuỗi có trông giống identifier hay không.

## 2. Client gửi khóa nghiệp vụ, không gửi tên SQL

Một API tìm đơn hàng có thể nhận:

```text
sort=createdAt
direction=desc
```

Server ánh xạ:

```text
createdAt   → o.created_at
totalAmount → o.total_amount
id          → o.id
```

Client không cần biết alias `o`, tên cột snake_case hoặc schema vật lý. Nhờ đó, đổi tên cột trong database không nhất thiết làm đổi hợp đồng API.

Allowlist phải gắn với use case. Một trường hợp lệ cho màn hình quản trị không mặc định hợp lệ cho API người dùng. Một cột tồn tại trong database cũng không mặc định được phép đọc, lọc hoặc sắp xếp từ mọi endpoint.

### Regex không thay thế được danh sách cho phép

Kiểm tra dạng:

```text
[A-Za-z_][A-Za-z0-9_]*
```

có thể loại nhiều ký tự cú pháp, nhưng vẫn có thể chấp nhận một tên cột nhạy cảm hoặc một bảng ngoài phạm vi. Nó chỉ kiểm tra hình thức, không kiểm tra quyền và ý nghĩa nghiệp vụ.

Đọc `information_schema` rồi cho phép mọi cột có thật cũng có cùng vấn đề. Metadata database không phải chính sách công khai dữ liệu.

## 3. Chuyển đầu vào sang enum ngay tại ranh giới ứng dụng

Ví dụ Java dùng các key có phân biệt hoa thường cho trường sắp xếp:

```java
package com.example.order.query;

import java.util.Map;

public enum OrderSortField {
    CREATED_AT,
    TOTAL_AMOUNT,
    ID;

    private static final Map<String, OrderSortField> PUBLIC_KEYS = Map.of(
        "createdAt", CREATED_AT,
        "totalAmount", TOTAL_AMOUNT,
        "id", ID
    );

    public static OrderSortField fromRequest(String value) {
        if (value == null) {
            return CREATED_AT;
        }

        String key = value.trim();
        OrderSortField field = PUBLIC_KEYS.get(key);
        if (field == null) {
            throw new IllegalArgumentException("Unsupported order sort field");
        }
        return field;
    }
}
```

Chiều sắp xếp chỉ có hai lựa chọn:

```java
package com.example.order.query;

import java.util.Locale;

public enum SortDirection {
    ASC,
    DESC;

    public static SortDirection fromRequest(String value) {
        if (value == null) {
            return DESC;
        }

        switch (value.trim().toLowerCase(Locale.ROOT)) {
            case "asc":
                return ASC;
            case "desc":
                return DESC;
            default:
                throw new IllegalArgumentException(
                    "Unsupported sort direction"
                );
        }
    }
}
```

Chính sách của ví dụ là:

- Thiếu giá trị thì dùng mặc định đã định nghĩa.
- Chuỗi rỗng hoặc lựa chọn không hợp lệ thì từ chối.
- Hướng sort không phân biệt hoa thường; key trường thì theo đúng các key công khai.
- Không sửa một chuỗi SQL lạ thành “gần giống” lựa chọn hợp lệ.

`trim()` hoặc chuyển hoa thường chỉ thực hiện chính sách chuẩn hóa đã chọn. Chúng không phải cơ chế loại bỏ SQL injection. Điều quyết định là giá trị cuối cùng phải thuộc tập hữu hạn đã khai báo.

Các giá trị đã chuyển thành enum cần được giữ trong suốt đường gọi; không quay lại dùng chuỗi request gốc ở một bước sau.

## 4. Dùng choose để sinh các đoạn ORDER BY cố định

Mapper nhận enum, không nhận một đoạn SQL tự do:

```java
package com.example.order.persistence.mybatis;

import java.util.List;

import com.example.order.query.OrderSortField;
import com.example.order.query.SortDirection;
import org.apache.ibatis.annotations.Param;

public interface OrderSearchMapper {
    List<OrderSummaryRow> search(
        @Param("tenantId") long tenantId,
        @Param("status") String status,
        @Param("sort") OrderSortField sort,
        @Param("direction") SortDirection direction,
        @Param("limit") int limit,
        @Param("offset") long offset
    );
}
```

XML minh họa với database hỗ trợ `LIMIT/OFFSET`, chẳng hạn PostgreSQL:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderSearchMapper">
  <resultMap id="summary"
             type="com.example.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="createdAt" column="created_at"/>
  </resultMap>

  <select id="search" resultMap="summary">
    SELECT o.id, o.status, o.total_amount, o.created_at
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
    <if test="status != null">
      AND o.status = #{status}
    </if>
    ORDER BY
    <choose>
      <when test="sort.name() == 'TOTAL_AMOUNT'">
        o.total_amount
      </when>
      <when test="sort.name() == 'ID'">
        o.id
      </when>
      <otherwise>
        o.created_at
      </otherwise>
    </choose>
    <choose>
      <when test="direction.name() == 'ASC'">ASC</when>
      <otherwise>DESC</otherwise>
    </choose>
    <if test="sort.name() != 'ID'">
      , o.id DESC
    </if>
    LIMIT #{limit} OFFSET #{offset}
  </select>
</mapper>
```

Trước khi gọi mapper, service bảo đảm `sort`, `direction` không null và thuộc các giá trị đã công bố; limit dương và có giới hạn tối đa, offset không âm. `OrderSummaryRow` có các thuộc tính tương ứng với `resultMap`.

`<otherwise>` trong ví dụ là nhánh cố định cho enum mặc định đã được chuẩn hóa, không phải cách chấp nhận mọi chuỗi client gửi. Lựa chọn lạ đã bị từ chối trước khi đến mapper. Khi thêm enum mới, cần cập nhật đồng thời allowlist, SQL và kiểm thử để không vô tình dùng nhánh mặc định sai nghĩa.

Tie-breaker `o.id DESC` làm thứ tự xác định khi các giá trị thời gian hoặc số tiền bằng nhau. Chiều tie-breaker ở đây được thiết kế cố định; nó không phải chuỗi do client cung cấp.

Mọi cột và từ khóa trong `ORDER BY` đều do người viết SQL quyết định. Dữ liệu tenant, trạng thái và phân trang vẫn đi qua binding.

## 5. Khi thật sự cần dùng ${} cho identifier

Có thể thiết kế enum chứa SQL fragment cố định:

```java
public enum ApprovedOrderColumn {
    CREATED_AT("o.created_at"),
    TOTAL_AMOUNT("o.total_amount");

    private final String sql;

    ApprovedOrderColumn(String sql) {
        this.sql = sql;
    }

    public String getSql() {
        return sql;
    }
}
```

Một mapper nhận đúng kiểu enum có thể dùng thuộc tính chứa chuỗi cố định. Tuy nhiên, cần giữ các bảo đảm:

1. Không có constructor hoặc setter nhận SQL từ request.
2. Mọi fragment được review như mã SQL.
3. Không truyền chuỗi request gốc vào một biến khác để nội suy.
4. Call site không có đường vòng nhận map hoặc string SQL tùy ý.
5. Hợp đồng null và giá trị mặc định rõ ràng.

`<choose>` thường làm tập đoạn SQL nhìn thấy ngay trong XML và không cần nội suy identifier. Enum chứa fragment có thể phù hợp khi cần chia sẻ lựa chọn giữa nhiều statement, nhưng không phải lý do để thêm `${rawInput}`.

Quoting identifier cũng không thay thế allowlist. Quote một tên cột có thể giải quyết một phần vấn đề cú pháp theo dialect, nhưng vẫn có thể cho phép chọn một cột không được phép. Database khác nhau còn có quy tắc quote và xử lý identifier khác nhau.

## 6. Tên bảng: chọn tập dữ liệu trước, chọn SQL sau

Không nên cho API nhận trực tiếp:

```text
tableName=orders_archive_2025
```

rồi chèn vào:

```xml
FROM ${tableName}
```

Một thiết kế rõ hơn là nhận lựa chọn nghiệp vụ:

```text
dataset=current
```

hoặc một lựa chọn archive đã được công bố. Server kiểm tra:

- Dataset có thuộc danh sách hỗ trợ không?
- Người gọi có quyền xem dataset đó không?
- Tenant và các ràng buộc dữ liệu nào vẫn phải áp dụng?
- Database/table đích nào thực hiện hợp đồng này?

### Tập bảng nhỏ: chọn method có SQL cố định

Ví dụ:

```java
public enum OrderDataset {
    CURRENT,
    ARCHIVE_2025
}
```

Tầng điều phối chọn mapper method theo enum:

```java
switch (dataset) {
    case CURRENT:
        return mapper.searchCurrent(tenantId, criteria);
    case ARCHIVE_2025:
        return mapper.searchArchive2025(tenantId, criteria);
    default:
        throw new IllegalArgumentException("Unsupported dataset");
}
```

Hai statement tương ứng có `FROM orders` và `FROM orders_archive_2025` cố định. Enum được tạo từ một bảng ánh xạ key công khai tương tự trường sort; null hoặc key lạ phải được xử lý trước switch.

Ví dụ archive là cấu trúc minh họa, không phải yêu cầu tự sinh bảng theo từng năm. Hai dataset cần có hợp đồng cột, bộ lọc và quyền truy cập rõ ràng; không mặc định bảng archive giống hệt bảng hiện tại.

### Nhiều partition hoặc shard: dùng registry đáng tin cậy

Nếu có nhiều bảng vật lý, server có thể có registry ánh xạ một lựa chọn đã xác thực sang bảng đích đã được provision. Registry phải do hệ thống kiểm soát, không được tạo bằng cách nhận nguyên tên bảng từ client.

Một số nguyên “năm” nằm trong khoảng cho phép chưa tự chứng minh người gọi được truy cập dữ liệu năm đó. Cũng không nên cho phép mọi bảng mà tài khoản database nhìn thấy.

Nếu việc định tuyến thay đổi SQL hoặc datasource, cần xem xét cache và vòng đời session cùng lúc. Thay tên bảng ở một plugin quá muộn có thể khiến khóa cache vẫn mô tả truy vấn trước khi định tuyến.

## 7. Allowlist cấu trúc không thay thế phân quyền

Một cột có thể hợp lệ về SQL nhưng vẫn không được phép trong một ngữ cảnh:

- Người dùng thường không được sort theo điểm rủi ro nội bộ.
- Một endpoint không được chọn bảng lưu dữ liệu quản trị.
- Tenant này không được truy cập archive của tenant khác.
- API danh sách không được yêu cầu một phép tính quá tốn kém chỉ vì biểu thức đó có sẵn.

Do đó, kiểm tra có thể diễn ra theo hai bước:

```text
Key có thuộc khả năng của endpoint không?
    → Người gọi có được dùng lựa chọn đó trong ngữ cảnh này không?
        → Ánh xạ sang SQL cố định và thực thi với bộ lọc bắt buộc.
```

`tenant_id = #{tenantId}` vẫn phải được giữ trong mọi nhánh query cần cô lập tenant. Chọn đúng tên bảng không tự bổ sung điều kiện này.

Tài khoản database với quyền tối thiểu giúp giới hạn hậu quả khi có lỗi, nhưng không thay thế validation và allowlist ở ứng dụng.

## 8. Tên cột cho lọc và projection cũng cần hợp đồng riêng

Cùng một cột không nhất thiết được phép cho cả đọc, lọc và sort. Có thể cần ba tập lựa chọn khác nhau:

```text
Trường trả về:
    id, orderNumber, totalAmount

Trường lọc:
    status, createdAfter

Trường sắp xếp:
    createdAt, totalAmount, id
```

Nếu xây một bộ lọc tổng quát, không chỉ kiểm soát tên cột. Cần kiểm soát cả toán tử, kiểu giá trị và cách bind. Không nhận nguyên một biểu thức như `column operator value` rồi nối vào SQL.

Ví dụ lựa chọn `createdAfter` có thể ánh xạ tới một điều kiện cố định:

```xml
AND o.created_at &gt;= #{createdAfter}
```

Client chọn một khả năng nghiệp vụ; server quyết định cột, toán tử và cách truyền giá trị.

Projection tùy chọn cũng không nên được xây từ một chuỗi tên cột phân cách bằng dấu phẩy do client gửi. Nếu cần, nhận một danh sách key, kiểm tra từng key, giới hạn số phần tử và dựng danh sách từ các đoạn SQL đã cho phép.

## 9. Nhiều điều kiện sort phải được mô hình hóa có cấu trúc

Thay vì nhận:

```text
sort=created_at desc,total_amount asc
```

có thể nhận một danh sách các đối tượng:

```json
[
  { "field": "createdAt", "direction": "desc" },
  { "field": "totalAmount", "direction": "asc" }
]
```

Mỗi `field` và `direction` đi qua cùng quy trình allowlist. Ngoài ra cần:

- Giới hạn số tiêu chí, chẳng hạn theo nhu cầu thật của endpoint.
- Quy định cách xử lý field bị lặp.
- Thêm tie-breaker xác định nếu cần.
- Chỉ cho phép những tổ hợp có chi phí chấp nhận được.
- Giữ thứ tự các tiêu chí rõ ràng.

Nếu hỗ trợ `NULLS FIRST`, `NULLS LAST`, collation hoặc một biểu thức tính toán, các lựa chọn đó cũng phải được mô hình hóa riêng hoặc ánh xạ sang template cố định. Không mở rộng trường `direction` thành một chuỗi SQL tự do.

## 10. Các cách phòng vệ dễ gây hiểu nhầm

| Cách làm | Giới hạn |
|---|---|
| Chỉ cho chọn từ dropdown ở giao diện | Client có thể gửi request trực tiếp |
| Xóa dấu nháy đơn | Identifier và mệnh đề SQL không chỉ dùng dấu nháy đơn |
| Chặn từ khóa bằng blacklist | Cú pháp, comment và dialect làm tập cần chặn khó đầy đủ |
| Kiểm tra tên chỉ có chữ, số, gạch dưới | Không chứng minh field/table được phép |
| Escape tên rồi đưa vào `${...}` | Không giải quyết phân quyền và ý nghĩa; quy tắc còn phụ thuộc dialect |
| Dùng `#{column}` thay tên cột | Bind giá trị không phải chọn identifier |
| Allowlist xong nhưng vẫn dùng request gốc | Đường đi SQL vẫn nhận đầu vào không tin cậy |
| Cho phép mọi cột có trong metadata | Lược đồ không phải hợp đồng truy cập công khai |

Một lỗi thường gặp là kiểm tra trên chuỗi đã chuẩn hóa nhưng lại chèn chuỗi gốc. Sau validation, chỉ truyền lựa chọn đã chuyển sang kiểu hoặc cấu trúc tin cậy.

Không cần cố “làm sạch” mọi chuỗi bất kỳ thành identifier. Nếu key không thuộc tập hỗ trợ, từ chối là một hành vi rõ ràng hơn và dễ kiểm chứng hơn.

## 11. Xử lý lỗi mà không biến lỗi SQL thành validation

Lựa chọn không hợp lệ nên bị từ chối trước khi gọi mapper. Không thử chạy tên cột mà client gửi rồi bắt lỗi “column not found” để quyết định key có hợp lệ hay không.

Thông báo cho client có thể nêu tham số không được hỗ trợ hoặc các key công khai được phép. Không cần trả stack trace, SQL đầy đủ, schema vật lý hoặc thông tin kết nối.

Nếu ghi log giá trị bị từ chối, cần sử dụng cơ chế log phù hợp và giới hạn dữ liệu theo chính sách của ứng dụng. Một chuỗi rất dài hoặc có ký tự điều khiển không nên làm log trở nên khó đọc hoặc gây tải ngoài dự kiến.

Có thể theo dõi số lần validation thất bại và tên endpoint để nhận biết lỗi tích hợp hoặc đầu vào bất thường mà không biến toàn bộ payload thành nhãn metric.

## 12. Kiểm thử theo ranh giới chuyển từ key sang SQL

### Kiểm tra parser allowlist

| Đầu vào | Kết quả theo ví dụ |
|---|---|
| Không có sort | `CREATED_AT` |
| `createdAt` | `CREATED_AT` |
| `totalAmount` | `TOTAL_AMOUNT` |
| `o.created_at` | Từ chối |
| `createdAt DESC` | Từ chối |
| `createdAt, id` | Từ chối |
| Chuỗi rỗng | Từ chối |
| Hướng `ASC` hoặc `asc` | `ASC` |
| Hướng `DESC NULLS LAST` | Từ chối |
| Hướng chứa comment hoặc dấu phân cách | Từ chối |

Test nên chứng minh đầu vào bị từ chối không làm mapper được gọi. Không chỉ kiểm tra một hàm trả về false rồi bỏ qua cách người gọi sử dụng kết quả đó.

### Kiểm tra mapper tích hợp

- Mỗi enum sinh đúng cột và chiều mong đợi.
- Thứ tự kết quả đúng cả khi giá trị sort bằng nhau.
- Tenant và điều kiện bắt buộc còn trong mọi nhánh.
- Giá trị lọc vẫn được bind, không xuất hiện như cú pháp SQL.
- Limit và offset được kiểm soát trước thực thi.
- Dataset được phép chọn đúng statement; dataset không có quyền bị từ chối.

Dữ liệu kiểm thử nên có nhiều hàng với thứ tự thời gian, ID và tổng tiền khác nhau. Nếu mọi hàng tình cờ có cùng thứ tự ở mọi cột, test có thể không phát hiện sort sai.

### Kiểm tra đường đi thực tế

Kiểm tra lớp nhận request, service và adapter cùng giữ lựa chọn đã chuẩn hóa. Một test chỉ gọi mapper bằng enum hợp lệ chưa chứng minh endpoint không có đường truyền một raw string vào `${...}` ở statement khác.

Nếu dùng plugin định tuyến hoặc biến đổi SQL, bổ sung kịch bản cache và các thứ tự plugin phù hợp. Allowlist đúng tại một điểm không chứng minh mọi đường query đã đi qua điểm đó.

## 13. Giữ tập lựa chọn nhỏ và có chủ đích

Mỗi cột, bảng hoặc biểu thức được cho phép là một khả năng mà endpoint cam kết cung cấp. Thêm lựa chọn cần xem cả ý nghĩa, quyền truy cập, kiểu dữ liệu, thứ tự và chi phí truy vấn.

Với MyBatis, cách rõ ràng là bind giá trị bằng `#{...}`, còn cấu trúc SQL được chọn từ các nhánh hoặc fragment cố định do server kiểm soát. Key công khai đi qua allowlist và chính sách truy cập trước khi thành câu lệnh; chuỗi request không được trở thành tên bảng, tên cột hay mệnh đề SQL tùy ý.